import asyncio
from typing import Optional, Tuple

import httpx

from app.core.config import Settings, get_settings
from app.core.exceptions import ProviderError
from app.core.logging import get_logger

logger = get_logger(__name__)

# Short multilingual prompt biases Whisper toward Aura Skincare terminology,
# order IDs, and Hinglish/Hindi transcription accuracy without adding noticeable latency.
_WHISPER_PROMPT = (
    "Aura Skincare customer support call in English, Hindi, or Hinglish. "
    "Order IDs like ORD-101, ORD-102, ORD-103, ORD-104, ORD-105, ORD-106. "
    "Terms: Vitamin C Serum, Sunscreen SPF 50, Face Wash, Night Repair Cream, Gift Box, Rose Toner, BlueDart, Delhivery, COD, UPI, cancel, refund, damaged."
)


class GroqSTTService:
    """Async Groq Whisper Speech-to-Text client with bounded retries and model fallback."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()

    async def transcribe(
        self,
        audio_bytes: bytes,
        filename: str = "utterance.wav",
        content_type: str = "audio/wav",
        language_hint: Optional[str] = None,
    ) -> Tuple[str, str]:
        """Returns (transcript_text, model_used)."""
        if not self.settings.groq_enabled:
            raise ProviderError(
                provider="groq_stt",
                message=(
                    "Groq API key is not configured on the server. "
                    "Add GROQ_API_KEY to backend/.env (free tier at console.groq.com, no credit card needed)."
                ),
            )
        if not audio_bytes or len(audio_bytes) < 512:
            return "", self.settings.groq_stt_model
        if len(audio_bytes) > self.settings.ws_max_audio_bytes:
            raise ProviderError(
                provider="groq_stt",
                message="Audio clip exceeded maximum allowed size. Please keep each message shorter.",
            )

        models = [self.settings.groq_stt_model]
        if self.settings.groq_stt_fallback_model and self.settings.groq_stt_fallback_model not in models:
            models.append(self.settings.groq_stt_fallback_model)

        # Only pass explicit ISO language hint when user forced English or Hindi.
        # For Auto-detect and Hinglish, let Whisper auto-detect so code-switching works naturally.
        iso_lang: Optional[str] = None
        if language_hint == "English":
            iso_lang = "en"
        elif language_hint == "Hindi":
            iso_lang = "hi"

        last_error: Optional[Exception] = None
        url = f"{self.settings.groq_base_url.rstrip('/')}/audio/transcriptions"
        headers = {"Authorization": f"Bearer {self.settings.groq_api_key.strip()}"}

        async with httpx.AsyncClient(timeout=self.settings.groq_timeout_seconds) as client:
            for model in models:
                for attempt in range(self.settings.groq_max_retries + 1):
                    data = {
                        "model": model,
                        "response_format": "json",
                        "temperature": "0",
                        "prompt": _WHISPER_PROMPT,
                    }
                    if iso_lang:
                        data["language"] = iso_lang

                    files = {"file": (filename, audio_bytes, content_type)}
                    try:
                        resp = await client.post(url, headers=headers, data=data, files=files)
                    except httpx.TimeoutException as exc:
                        last_error = exc
                        if attempt < self.settings.groq_max_retries:
                            await asyncio.sleep(0.35 * (attempt + 1))
                            continue
                        break
                    except httpx.HTTPError as exc:
                        last_error = exc
                        if attempt < self.settings.groq_max_retries:
                            await asyncio.sleep(0.35 * (attempt + 1))
                            continue
                        break

                    if resp.status_code == 200:
                        payload = resp.json()
                        text = str(payload.get("text", "")).strip()
                        return text, model

                    if resp.status_code == 401:
                        raise ProviderError(
                            provider="groq_stt",
                            message="Groq API key was rejected (401 Unauthorized). Check GROQ_API_KEY in server environment variables.",
                        )
                    if resp.status_code == 429:
                        last_error = ProviderError(
                            provider="groq_stt",
                            message="Groq Whisper free-tier rate limit reached. Trying fallback or please wait a moment and speak again.",
                            retryable=True,
                            quota_exceeded=True,
                        )
                        # Try fallback model right away on rate limit
                        break
                    if resp.status_code >= 500 and attempt < self.settings.groq_max_retries:
                        last_error = ProviderError(provider="groq_stt", message=f"Groq STT HTTP {resp.status_code}", retryable=True)
                        await asyncio.sleep(0.4 * (attempt + 1))
                        continue

                    detail = ""
                    try:
                        detail = resp.json().get("error", {}).get("message", "")
                    except Exception:
                        detail = resp.text[:200]
                    last_error = ProviderError(
                        provider="groq_stt",
                        message=f"Speech-to-text failed ({resp.status_code}): {detail or 'Unknown Groq Whisper error.'}",
                    )
                    break

        if isinstance(last_error, ProviderError):
            raise last_error
        raise ProviderError(
            provider="groq_stt",
            message="Speech-to-text request timed out or failed to reach Groq. Please try speaking again.",
            retryable=True,
        )
