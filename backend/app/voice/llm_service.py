import asyncio
import json
import re
from typing import Any, Callable, Dict, List, Optional, Tuple

import httpx

from app.core.config import Settings, get_settings
from app.core.exceptions import ProviderError
from app.core.logging import get_logger
from app.tools.order_tools import TOOL_SCHEMAS

logger = get_logger(__name__)

# Clean spoken text (strip accidental markdown/asterisks/bullets)
_MD_RE = re.compile(r"[*_`#]+")
_MULTI_SPACE_RE = re.compile(r"\s{2,}")


def clean_for_speech(text: str) -> str:
    if not text:
        return ""
    cleaned = _MD_RE.sub("", text)
    cleaned = re.sub(r"^\s*[-•]\s+", "", cleaned, flags=re.MULTILINE)
    cleaned = cleaned.replace("\n", " ")
    cleaned = _MULTI_SPACE_RE.sub(" ", cleaned).strip()
    return cleaned


def split_into_sentences(text: str) -> List[str]:
    """Split reply into concise natural clauses/sentences for rapid first-audio TTS playback."""
    cleaned = clean_for_speech(text)
    if not cleaned:
        return []
    parts = re.split(r"(?<=[.!?।])\s+", cleaned)
    return [p.strip() for p in parts if p.strip()]


class GroqLLMService:
    """Async Groq Chat Completions client with tool calling, model fallback, and token optimization."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()

    def _trim_history(self, messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Keep system prompt + recent conversation turns to stay well inside free-tier 8K TPM."""
        max_non_system = max(4, self.settings.groq_max_history_messages)
        if not messages:
            return []
        system_msgs = [m for m in messages if m.get("role") == "system"]
        rest = [m for m in messages if m.get("role") != "system"]
        if len(rest) > max_non_system:
            rest = rest[-max_non_system:]
            # Avoid starting on an orphaned tool message
            while rest and rest[0].get("role") == "tool":
                rest.pop(0)
        return system_msgs[:1] + rest

    async def _post_completion(
        self,
        client: httpx.AsyncClient,
        model: str,
        messages: List[Dict[str, Any]],
        max_tokens: int,
        use_tools: bool = True,
        temperature: float = 0.35,
    ) -> Dict[str, Any]:
        url = f"{self.settings.groq_base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.settings.groq_api_key.strip()}",
            "Content-Type": "application/json",
        }
        payload: Dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if use_tools:
            payload["tools"] = TOOL_SCHEMAS
            payload["tool_choice"] = "auto"

        # Tune reasoning overhead down for ultra-low voice latency on reasoning-capable models
        lower_model = model.lower()
        if "gpt-oss" in lower_model:
            payload["reasoning_effort"] = "low"
        elif "qwen" in lower_model:
            payload["reasoning_effort"] = "none"

        for attempt in range(self.settings.groq_max_retries + 1):
            try:
                resp = await client.post(url, headers=headers, json=payload)
            except (httpx.TimeoutException, httpx.HTTPError) as exc:
                if attempt < self.settings.groq_max_retries:
                    await asyncio.sleep(0.3 * (attempt + 1))
                    continue
                raise ProviderError(
                    provider="groq_llm",
                    message="AI response timed out or could not reach Groq. Please try again.",
                    retryable=True,
                ) from exc

            if resp.status_code == 200:
                return resp.json()

            if resp.status_code == 400 and ("reasoning_effort" in resp.text or "reasoning" in resp.text):
                # Gracefully drop optional reasoning param if a model revision rejects it
                payload.pop("reasoning_effort", None)
                continue

            if resp.status_code == 401:
                raise ProviderError(
                    provider="groq_llm",
                    message="Groq API key was rejected (401 Unauthorized). Check GROQ_API_KEY in backend environment variables.",
                )

            if resp.status_code == 429:
                # Try once after short backoff on per-minute TPM/RPM spikes before switching models
                retry_after = 0.0
                try:
                    retry_after = float(resp.headers.get("retry-after", "0"))
                except ValueError:
                    retry_after = 0.0
                raise ProviderError(
                    provider="groq_llm",
                    message=f"Groq free-tier rate limit reached for {model} (retry_after={retry_after}s).",
                    retryable=True,
                    quota_exceeded=True,
                )

            if resp.status_code == 404:
                raise ProviderError(
                    provider="groq_llm",
                    message=f"Model {model} is unavailable on Groq.",
                    retryable=True,
                )

            if resp.status_code >= 500 and attempt < self.settings.groq_max_retries:
                await asyncio.sleep(0.35 * (attempt + 1))
                continue

            detail = ""
            try:
                detail = resp.json().get("error", {}).get("message", "")
            except Exception:
                detail = resp.text[:240]
            raise ProviderError(
                provider="groq_llm",
                message=f"LLM request failed ({resp.status_code}): {detail or 'Unknown Groq LLM error.'}",
            )

        raise ProviderError(provider="groq_llm", message="Groq LLM request exhausted retries.", retryable=True)

    async def generate_reply_with_tools(
        self,
        messages: List[Dict[str, Any]],
        reply_length: str,
        tool_dispatcher: Callable[[str, Dict[str, Any]], Dict[str, Any]],
        max_tool_rounds: int = 3,
    ) -> Tuple[str, str]:
        """
        Execute multi-step Groq LLM chat with real server-side tool execution.
        Returns (final_spoken_text, model_used).
        """
        if not self.settings.groq_enabled:
            raise ProviderError(
                provider="groq_llm",
                message=(
                    "Groq API key is not configured on the server. "
                    "Add GROQ_API_KEY to backend/.env (free tier at console.groq.com, no credit card needed)."
                ),
            )

        max_tokens = 140 if reply_length == "Short" else 280
        working_messages = list(self._trim_history(messages))
        models = self.settings.llm_model_chain

        last_error: Optional[ProviderError] = None
        convo = list(working_messages)
        completed_rounds = 0
        async with httpx.AsyncClient(timeout=self.settings.groq_timeout_seconds) as client:
            for model in models:
                try:
                    for round_idx in range(completed_rounds, max_tool_rounds + 1):
                        use_tools = round_idx < max_tool_rounds
                        data = await self._post_completion(
                            client=client,
                            model=model,
                            messages=convo,
                            max_tokens=max_tokens,
                            use_tools=use_tools,
                        )
                        choices = data.get("choices") or []
                        if not choices:
                            raise ProviderError(provider="groq_llm", message="Groq returned an empty response.")
                        msg = choices[0].get("message") or {}
                        tool_calls = msg.get("tool_calls") or []

                        if tool_calls and use_tools:
                            # Append assistant tool_calls turn
                            convo.append(
                                {
                                    "role": "assistant",
                                    "content": msg.get("content") or "",
                                    "tool_calls": tool_calls,
                                }
                            )
                            for tc in tool_calls:
                                tc_id = tc.get("id", f"call_{round_idx}")
                                fn = tc.get("function") or {}
                                fn_name = str(fn.get("name", ""))
                                raw_args = fn.get("arguments") or "{}"
                                try:
                                    parsed_args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
                                except json.JSONDecodeError:
                                    parsed_args = {}

                                tool_result = tool_dispatcher(fn_name, parsed_args)
                                convo.append(
                                    {
                                        "role": "tool",
                                        "tool_call_id": tc_id,
                                        "name": fn_name,
                                        "content": json.dumps(tool_result, ensure_ascii=False),
                                    }
                                )
                            completed_rounds = round_idx + 1
                            continue

                        content = clean_for_speech(str(msg.get("content") or ""))
                        if content:
                            return content, model
                        # Rare empty final turn after tool call: ask once without tools
                        if round_idx < max_tool_rounds:
                            completed_rounds = round_idx + 1
                            continue
                        return "I have processed that request. Is there anything else I can help you with for Aura Skincare?", model

                except ProviderError as exc:
                    last_error = exc
                    if exc.retryable:
                        logger.warning(
                            "Groq LLM model fallback triggered",
                            extra={"extra_fields": {"model": model, "code": exc.code, "reason": exc.message}},
                        )
                        continue
                    raise

        if last_error:
            raise last_error
        raise ProviderError(provider="groq_llm", message="All configured Groq LLM models failed.", retryable=True)
