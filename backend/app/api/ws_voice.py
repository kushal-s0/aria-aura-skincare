import asyncio
import base64
import json
import time
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.config import get_settings
from app.core import database
from app.core.exceptions import ProviderError
from app.core.logging import get_logger
from app.core.security import redact_phone_digits, verify_workspace_token
from app.policies.brand_policies import sanitize_custom_instructions
from app.policies.prompts import build_system_prompt
from app.repositories.call_repo import CallRepository
from app.repositories.settings_repo import SettingsRepository
from app.services.seed_service import ensure_workspace_seeded
from app.tools.executor import ToolExecutor
from app.voice.llm_service import GroqLLMService, split_into_sentences
from app.voice.session_manager import ActiveCallSession
from app.voice.stt_service import GroqSTTService
from app.voice.tts_service import SarvamTTSService

logger = get_logger(__name__)
router = APIRouter(tags=["voice-ws"])

_GREETING_BY_LANG = {
    "English": "Hi! I'm Aria from Aura Skincare support. How can I help you today?",
    "Hindi": "नमस्ते! मैं ऑरा स्किनकेयर से आर्या हूँ। बताइए, मैं आपकी क्या मदद कर सकती हूँ?",
    "Hinglish": "Hi! Main Aria hoon Aura Skincare support se. Bataiye, aaj main aapki kya help kar sakti hoon?",
    "Auto-detect": "Hi! I'm Aria from Aura Skincare support. How can I help you today?",
}

_SILENCE_CHECKIN = {
    "English": "Are you still there? I'm happy to help whenever you're ready.",
    "Hindi": "क्या आप अभी भी लाइन पर हैं? जब आप तैयार हों, मैं मदद करने के लिए यहाँ हूँ।",
    "Hinglish": "Kya aap abhi bhi line par hain? Jab aap ready hon, bataiye main help karne ke liye yahan hoon.",
}

_SILENCE_GOODBYE = {
    "English": "Since I haven't heard back, I'll end this call for now. Feel free to reach out to Aura Skincare anytime. Take care!",
    "Hindi": "काफी देर से आपकी आवाज़ नहीं आई, इसलिए मैं अभी यह कॉल समाप्त कर रही हूँ। जरूरत पड़ने पर फिर से संपर्क करें। धन्यवाद!",
    "Hinglish": "Kaafi der se koi response nahi mila, isliye main abhi call end kar rahi hoon. Jab bhi zaroorat ho Aura Skincare se dobara connect karein. Take care!",
}

_MAX_DURATION_GOODBYE = (
    "We've reached the 10-minute demo call limit, so I'll wrap up this call now. Thank you for contacting Aura Skincare!"
)


async def _safe_send(ws: WebSocket, payload: Dict[str, Any]) -> None:
    try:
        await ws.send_text(json.dumps(payload, ensure_ascii=False))
    except Exception:
        pass


@router.websocket("/ws/voice")
async def voice_websocket(ws: WebSocket):
    await ws.accept()
    cfg = get_settings()
    db = database.SessionLocal()
    session: Optional[ActiveCallSession] = None
    active_task: Optional[asyncio.Task] = None

    stt_svc = GroqSTTService(cfg)
    llm_svc = GroqLLMService(cfg)
    tts_svc = SarvamTTSService(cfg)

    async def process_user_utterance(
        turn_id: int,
        user_text: str,
        eos_server_ms: float,
        stt_ms: float,
    ) -> None:
        nonlocal session
        if not session or session.is_turn_cancelled(turn_id):
            return

        await _safe_send(ws, {"type": "state", "state": "thinking", "turn_id": turn_id})

        detected_lang = session.add_customer_turn(user_text)
        redacted_user = redact_phone_digits(user_text, session.verification.known_phone_digits)
        await _safe_send(
            ws,
            {
                "type": "transcript",
                "speaker": "customer",
                "text": redacted_user,
                "language": detected_lang,
                "turn_id": turn_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )

        # Build fresh system prompt every turn so mid-call Tone / Length / Language / Custom Instructions apply immediately!
        sys_prompt, policy_warnings = build_system_prompt(
            session.current_voice_settings,
            session.verification.summarize_for_prompt(),
        )
        if policy_warnings:
            await _safe_send(ws, {"type": "policy_warning", "warnings": policy_warnings})

        messages = [{"role": "system", "content": sys_prompt}] + list(session.conversation_messages)
        executor = ToolExecutor(db, session.workspace_id, session.verification)
        emitted_tool_events = []

        def dispatch_tool(name: str, args: Dict[str, Any]) -> Dict[str, Any]:
            result = executor.execute(name, args)
            log_entry = session.verification.tool_logs[-1] if session.verification.tool_logs else None
            if log_entry:
                emitted_tool_events.append(log_entry)
            return result

        try:
            llm_start = time.perf_counter()
            reply_text, llm_model = await llm_svc.generate_reply_with_tools(
                messages=messages,
                reply_length=session.current_voice_settings.get("reply_length", "Short"),
                tool_dispatcher=dispatch_tool,
            )
            llm_ms = round((time.perf_counter() - llm_start) * 1000, 1)
        except ProviderError as exc:
            await _safe_send(
                ws,
                {
                    "type": "error",
                    "code": exc.code,
                    "message": exc.message,
                    "recoverable": True,
                },
            )
            await _safe_send(ws, {"type": "state", "state": "listening", "turn_id": turn_id})
            return
        except asyncio.CancelledError:
            return
        except Exception:
            logger.exception("Unexpected error in voice turn")
            await _safe_send(
                ws,
                {
                    "type": "error",
                    "code": "TURN_ERROR",
                    "message": "Something went wrong while generating Aria's reply. Please try speaking again.",
                    "recoverable": True,
                },
            )
            await _safe_send(ws, {"type": "state", "state": "listening", "turn_id": turn_id})
            return

        # Stale response check (barge-in or call end happened while LLM/tool was running)
        if session.is_turn_cancelled(turn_id):
            logger.info("Discarding stale cancelled response", extra={"extra_fields": {"turn_id": turn_id}})
            return

        # Stream tool events & handoff card to UI immediately
        for log_entry in emitted_tool_events:
            await _safe_send(ws, {"type": "tool_event", "event": log_entry, "turn_id": turn_id})
            if log_entry["tool_name"] == "cancel_order" and log_entry["result"].get("cancelled"):
                await _safe_send(
                    ws,
                    {
                        "type": "order_updated",
                        "order_id": log_entry["result"].get("order_id"),
                        "status": "Cancelled",
                    },
                )
            if log_entry["tool_name"] == "transfer_to_human" and log_entry["result"].get("handoff"):
                await _safe_send(ws, {"type": "handoff", "handoff": log_entry["result"]["handoff"]})

        server_total_ms = round((time.perf_counter() - eos_server_ms) * 1000, 1)
        redacted_reply = redact_phone_digits(reply_text, session.verification.known_phone_digits)
        session.add_aria_turn(redacted_reply, latency_ms=server_total_ms, language=detected_lang)

        # Optional Sarvam AI TTS when explicitly chosen & configured; automatic fallback to browser SpeechSynthesis
        voice_id = str(session.current_voice_settings.get("voice_id", "browser-auto-primary"))
        tts_provider = "browser"
        tts_audio_b64: Optional[str] = None
        tts_fallback_reason: Optional[str] = None

        if voice_id.startswith("sarvam:") and tts_svc.is_available:
            audio_bytes, tts_provider, tts_fallback_reason = await tts_svc.synthesize(
                text=redacted_reply,
                language=detected_lang,
                voice_id=voice_id,
                speed=float(session.current_voice_settings.get("speed", 1.0)),
            )
            if audio_bytes and not session.is_turn_cancelled(turn_id):
                tts_audio_b64 = base64.b64encode(audio_bytes).decode("ascii")

        if session.is_turn_cancelled(turn_id):
            return

        await _safe_send(
            ws,
            {
                "type": "aria_response",
                "turn_id": turn_id,
                "text": redacted_reply,
                "sentences": split_into_sentences(redacted_reply),
                "language": detected_lang,
                "model": llm_model,
                "stt_ms": stt_ms,
                "llm_ms": llm_ms,
                "server_latency_ms": server_total_ms,
                "tts_provider": tts_provider,
                "tts_audio_base64": tts_audio_b64,
                "tts_fallback_reason": tts_fallback_reason,
                "voice_settings": {
                    "speed": session.current_voice_settings.get("speed", 1.0),
                    "tone": session.current_voice_settings.get("tone", "Friendly"),
                    "voice_id": voice_id,
                    "language": session.current_voice_settings.get("language", "Auto-detect"),
                    "reply_length": session.current_voice_settings.get("reply_length", "Short"),
                },
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )
        await _safe_send(ws, {"type": "state", "state": "speaking", "turn_id": turn_id})

    try:
        while True:
            raw = await ws.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                await _safe_send(ws, {"type": "error", "code": "INVALID_JSON", "message": "Invalid WebSocket message format."})
                continue

            msg_type = msg.get("type")

            if msg_type == "ping":
                await _safe_send(ws, {"type": "pong", "ts": time.time()})
                continue

            if msg_type == "init":
                ws_id = msg.get("workspace_id")
                ws_token = msg.get("workspace_token")
                if not verify_workspace_token(ws_id, ws_token):
                    await _safe_send(
                        ws,
                        {
                            "type": "error",
                            "code": "UNAUTHORIZED_WORKSPACE",
                            "message": "Invalid workspace session. Please refresh the page.",
                            "fatal": True,
                        },
                    )
                    await ws.close(code=4001)
                    return

                ensure_workspace_seeded(db, ws_id)
                settings_repo = SettingsRepository(db)
                stored_settings = settings_repo.to_dict(settings_repo.get_or_create(ws_id))
                call_id = CallRepository(db).next_call_id(ws_id)
                session = ActiveCallSession(
                    workspace_id=ws_id,
                    call_id=call_id,
                    initial_voice_settings=dict(stored_settings),
                    current_voice_settings=dict(stored_settings),
                )

                lang = stored_settings.get("language", "Auto-detect")
                greeting = _GREETING_BY_LANG.get(lang, _GREETING_BY_LANG["English"])
                if lang != "Auto-detect":
                    session.detected_language = lang
                session.add_aria_turn(greeting, latency_ms=None, language=session.detected_language)

                _, warnings = sanitize_custom_instructions(stored_settings.get("custom_instructions", ""))
                await _safe_send(
                    ws,
                    {
                        "type": "session_ready",
                        "call_id": call_id,
                        "voice_settings": stored_settings,
                        "greeting": greeting,
                        "policy_warnings": warnings,
                        "max_duration_seconds": cfg.max_call_duration_seconds,
                    },
                )
                await _safe_send(ws, {"type": "state", "state": "speaking", "turn_id": 0})
                continue

            if not session:
                await _safe_send(ws, {"type": "error", "code": "NO_SESSION", "message": "Call session has not been initialized."})
                continue

            # Enforce hard demo call duration limit (cost protection)
            elapsed = time.monotonic() - session.started_mono
            if elapsed >= cfg.max_call_duration_seconds and msg_type not in ("end_call", "client_latency"):
                session.add_aria_turn(_MAX_DURATION_GOODBYE)
                summary = session.persist(db, ended_reason="max_duration")
                await _safe_send(ws, {"type": "force_end", "text": _MAX_DURATION_GOODBYE, "reason": "max_duration", "summary": summary})
                await _safe_send(ws, {"type": "state", "state": "ended"})
                return

            if msg_type == "settings_update":
                incoming = msg.get("settings") or {}
                updated = session.apply_settings_update(incoming)
                _, warnings = sanitize_custom_instructions(updated.get("custom_instructions", ""))
                await _safe_send(
                    ws,
                    {
                        "type": "settings_updated",
                        "settings": updated,
                        "policy_warnings": warnings,
                        "message": "Settings updated — active from Aria's next reply.",
                    },
                )
                continue

            if msg_type == "barge_in":
                cancelled_id = session.cancel_active_turn()
                if active_task and not active_task.done():
                    active_task.cancel()
                session.mark_last_aria_interrupted()
                await _safe_send(ws, {"type": "cancelled", "cancelled_turn_id": cancelled_id})
                await _safe_send(ws, {"type": "state", "state": "listening"})
                continue

            if msg_type == "client_latency":
                lat = msg.get("latency_ms")
                if isinstance(lat, (int, float)):
                    session.record_client_latency(float(lat))
                continue

            if msg_type == "silence_timeout":
                stage = msg.get("stage", "checkin")
                lang_key = session.detected_language if session.detected_language in _SILENCE_CHECKIN else "English"
                if stage == "checkin" and not session.silence_checkin_sent:
                    session.silence_checkin_sent = True
                    text = _SILENCE_CHECKIN[lang_key]
                    session.add_aria_turn(text, language=session.detected_language)
                    await _safe_send(ws, {"type": "aria_prompt", "kind": "silence_checkin", "text": text, "language": session.detected_language})
                    await _safe_send(ws, {"type": "state", "state": "speaking"})
                elif stage == "end":
                    text = _SILENCE_GOODBYE[lang_key]
                    session.add_aria_turn(text, language=session.detected_language)
                    summary = session.persist(db, ended_reason="silence_timeout")
                    await _safe_send(ws, {"type": "force_end", "text": text, "reason": "silence_timeout", "summary": summary})
                    await _safe_send(ws, {"type": "state", "state": "ended"})
                    return
                continue

            if msg_type == "audio_turn":
                # Cancel any previous in-flight generation immediately
                session.cancel_active_turn()
                if active_task and not active_task.done():
                    active_task.cancel()
                turn_id = session.next_turn_id()
                eos_server_start = time.perf_counter()

                audio_b64 = msg.get("audio_base64") or ""
                mime_type = str(msg.get("mime_type") or "audio/wav")
                ext = "webm" if "webm" in mime_type else ("ogg" if "ogg" in mime_type else "wav")

                try:
                    audio_bytes = base64.b64decode(audio_b64)
                except Exception:
                    await _safe_send(ws, {"type": "error", "code": "BAD_AUDIO", "message": "Invalid audio payload."})
                    continue

                await _safe_send(ws, {"type": "state", "state": "thinking", "turn_id": turn_id})
                try:
                    stt_start = time.perf_counter()
                    transcript, stt_model = await stt_svc.transcribe(
                        audio_bytes=audio_bytes,
                        filename=f"turn_{turn_id}.{ext}",
                        content_type=mime_type,
                        language_hint=session.current_voice_settings.get("language"),
                    )
                    stt_ms = round((time.perf_counter() - stt_start) * 1000, 1)
                except ProviderError as exc:
                    await _safe_send(ws, {"type": "error", "code": exc.code, "message": exc.message, "recoverable": True})
                    await _safe_send(ws, {"type": "state", "state": "listening"})
                    continue

                if session.is_turn_cancelled(turn_id):
                    continue

                if not transcript or len(transcript.strip()) < 2:
                    await _safe_send(ws, {"type": "state", "state": "listening"})
                    continue

                logger.info("STT completed", extra={"extra_fields": {"model": stt_model, "stt_ms": stt_ms}})
                active_task = asyncio.create_task(
                    process_user_utterance(turn_id, transcript, eos_server_start, stt_ms)
                )
                continue

            if msg_type == "text_turn":
                # Supports keyboard/accessibility fallback & automated WebSocket tests
                text = str(msg.get("text") or "").strip()
                if not text:
                    continue
                session.cancel_active_turn()
                if active_task and not active_task.done():
                    active_task.cancel()
                turn_id = session.next_turn_id()
                eos_server_start = time.perf_counter()
                active_task = asyncio.create_task(
                    process_user_utterance(turn_id, text, eos_server_start, 0.0)
                )
                continue

            if msg_type == "end_call":
                session.cancel_active_turn()
                if active_task and not active_task.done():
                    active_task.cancel()
                reason = str(msg.get("reason") or "completed")
                summary = session.persist(db, ended_reason=reason)
                await _safe_send(ws, {"type": "call_ended", "summary": summary})
                await _safe_send(ws, {"type": "state", "state": "ended"})
                return

    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected")
    except Exception:
        logger.exception("WebSocket loop error")
    finally:
        if active_task and not active_task.done():
            active_task.cancel()
        if session and not session.saved_to_db:
            try:
                session.persist(db, ended_reason="disconnected")
            except Exception:
                logger.exception("Failed persisting call on disconnect")
        db.close()
