import statistics
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.core.security import redact_phone_digits
from app.repositories.call_repo import CallRepository
from app.services.call_analytics import (
    build_event_based_summary,
    classify_intent,
    classify_sentiment,
    determine_resolution_status,
)
from app.tools.executor import SessionVerificationState
from app.tools.normalizer import (
    detect_cancellation_confirmation,
    detect_language,
    is_cancellation_confirmation_question,
    normalize_order_id,
)


@dataclass
class ActiveCallSession:
    workspace_id: str
    call_id: str
    initial_voice_settings: Dict[str, Any]
    current_voice_settings: Dict[str, Any]
    started_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    started_mono: float = field(default_factory=time.monotonic)
    verification: SessionVerificationState = field(default_factory=SessionVerificationState)
    conversation_messages: List[Dict[str, Any]] = field(default_factory=list)
    transcript: List[Dict[str, Any]] = field(default_factory=list)
    latencies_ms: List[float] = field(default_factory=list)
    settings_changes: List[Dict[str, Any]] = field(default_factory=list)
    detected_language: str = "English"
    active_turn_id: int = 0
    cancelled_turn_ids: set[int] = field(default_factory=set)
    silence_checkin_sent: bool = False
    ended: bool = False
    ended_reason: str = "completed"
    saved_to_db: bool = False

    def next_turn_id(self) -> int:
        self.active_turn_id += 1
        return self.active_turn_id

    def cancel_active_turn(self) -> int:
        if self.active_turn_id > 0:
            self.cancelled_turn_ids.add(self.active_turn_id)
        return self.active_turn_id

    def is_turn_cancelled(self, turn_id: int) -> bool:
        return turn_id in self.cancelled_turn_ids or self.ended

    def apply_settings_update(self, new_settings: Dict[str, Any]) -> Dict[str, Any]:
        changed: Dict[str, Any] = {}
        for key in (
            "speed",
            "tone",
            "voice_id",
            "voice_label",
            "language",
            "reply_length",
            "custom_instructions",
            "silence_checkin_seconds",
            "silence_end_seconds",
        ):
            if key in new_settings and new_settings[key] != self.current_voice_settings.get(key):
                changed[key] = {
                    "from": self.current_voice_settings.get(key),
                    "to": new_settings[key],
                }
                self.current_voice_settings[key] = new_settings[key]
        if changed:
            self.settings_changes.append(
                {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "changes": changed,
                }
            )
        return dict(self.current_voice_settings)

    def add_customer_turn(self, raw_text: str) -> str:
        text = raw_text.strip()
        if not text:
            return ""

        # Reset silence check-in whenever the customer actually speaks
        self.silence_checkin_sent = False

        # Language detection (honor explicit manager override when set)
        configured_lang = self.current_voice_settings.get("language", "Auto-detect")
        detected = detect_language(text)
        self.detected_language = configured_lang if configured_lang != "Auto-detect" else detected

        # Track referenced order ID if spoken
        mentioned_oid = normalize_order_id(text)
        if mentioned_oid:
            self.verification.last_referenced_order_id = mentioned_oid

        # Strict server-side confirmation state update:
        # Only set cancellation_confirmed_order_id when Aria previously asked confirmation
        # AND the customer replies clearly affirmative on this turn.
        pending = self.verification.pending_cancellation_order_id
        if pending:
            verdict = detect_cancellation_confirmation(text)
            if verdict == "confirmed":
                self.verification.cancellation_confirmed_order_id = pending
            elif verdict == "denied":
                self.verification.pending_cancellation_order_id = None
                self.verification.cancellation_confirmed_order_id = None
                self.verification.cancellation_outcome = "CANCEL_DECLINED_BY_CUSTOMER"
            else:
                self.verification.cancellation_confirmed_order_id = None

        self.conversation_messages.append({"role": "user", "content": text})
        redacted = redact_phone_digits(text, self.verification.known_phone_digits)
        self.transcript.append(
            {
                "speaker": "customer",
                "text": redacted,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "language": self.detected_language,
                "latency_ms": None,
                "interrupted": False,
            }
        )
        return self.detected_language

    def add_aria_turn(
        self,
        text: str,
        latency_ms: Optional[float] = None,
        interrupted: bool = False,
        language: Optional[str] = None,
    ) -> None:
        cleaned = text.strip()
        if not cleaned:
            return

        # Check if Aria explicitly asked a cancellation confirmation question for a verified Processing order
        for oid, info in self.verification.verified_orders.items():
            if info.get("status") == "Processing" and is_cancellation_confirmation_question(cleaned, oid):
                self.verification.pending_cancellation_order_id = oid
                break

        self.conversation_messages.append({"role": "assistant", "content": cleaned})
        if latency_ms is not None and latency_ms >= 0:
            self.latencies_ms.append(round(float(latency_ms), 1))

        self.transcript.append(
            {
                "speaker": "aria",
                "text": redact_phone_digits(cleaned, self.verification.known_phone_digits),
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "language": language or self.detected_language,
                "latency_ms": round(float(latency_ms), 1) if latency_ms is not None else None,
                "interrupted": interrupted,
            }
        )

    def add_system_note(self, text: str) -> None:
        self.transcript.append(
            {
                "speaker": "system",
                "text": redact_phone_digits(text, self.verification.known_phone_digits),
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "language": self.detected_language,
                "latency_ms": None,
                "interrupted": False,
            }
        )

    def mark_last_aria_interrupted(self) -> None:
        for entry in reversed(self.transcript):
            if entry.get("speaker") == "aria":
                entry["interrupted"] = True
                break

    def record_client_latency(self, latency_ms: float) -> None:
        """Record actual browser-measured EOS -> first audible AI output latency."""
        if 0 < latency_ms < 60000:
            rounded = round(float(latency_ms), 1)
            # Replace placeholder server latency on latest aria turn if present
            if self.latencies_ms:
                self.latencies_ms[-1] = rounded
            else:
                self.latencies_ms.append(rounded)
            for entry in reversed(self.transcript):
                if entry.get("speaker") == "aria":
                    entry["latency_ms"] = rounded
                    break

    def persist(self, db: Session, ended_reason: Optional[str] = None) -> Dict[str, Any]:
        """Finalize and save the call record to the database exactly once (idempotent)."""
        if ended_reason:
            self.ended_reason = ended_reason
        self.ended = True

        ended_at = datetime.now(timezone.utc)
        duration = round(max(0.0, time.monotonic() - self.started_mono), 1)
        customer_turns = sum(1 for t in self.transcript if t.get("speaker") == "customer")

        intent = classify_intent(self.transcript, self.verification.tools_used, self.verification.handoff_details)
        sentiment = classify_sentiment(self.transcript)
        resolution = determine_resolution_status(
            tools_used=self.verification.tools_used,
            handoff=self.verification.handoff_details,
            cancellation_outcome=self.verification.cancellation_outcome,
            ended_reason=self.ended_reason,
            customer_turns=customer_turns,
        )

        # Ensure all transcript lines are redacted with all known session phone digits
        redacted_transcript = [
            {
                **t,
                "text": redact_phone_digits(str(t.get("text", "")), self.verification.known_phone_digits),
            }
            for t in self.transcript
        ]

        summary = build_event_based_summary(
            intent=intent,
            order_id=self.verification.last_referenced_order_id,
            verified=self.verification.is_verified,
            tools_used=self.verification.tools_used,
            verification_outcome=self.verification.verification_outcome,
            cancellation_outcome=self.verification.cancellation_outcome,
            handoff=self.verification.handoff_details,
            ended_reason=self.ended_reason,
            known_digits=self.verification.known_phone_digits,
            customer_turns=customer_turns,
        )

        avg_lat = round(statistics.mean(self.latencies_ms), 1) if self.latencies_ms else None
        med_lat = round(statistics.median(self.latencies_ms), 1) if self.latencies_ms else None

        voice_summary = {
            "speed": self.current_voice_settings.get("speed", 1.0),
            "tone": self.current_voice_settings.get("tone", "Friendly"),
            "voice_id": self.current_voice_settings.get("voice_id", "browser-auto-primary"),
            "voice_label": self.current_voice_settings.get("voice_label", "Auto English/Hindi (Default)"),
            "language": self.current_voice_settings.get("language", "Auto-detect"),
            "reply_length": self.current_voice_settings.get("reply_length", "Short"),
        }
        init_summary = {
            "speed": self.initial_voice_settings.get("speed", 1.0),
            "tone": self.initial_voice_settings.get("tone", "Friendly"),
            "voice_id": self.initial_voice_settings.get("voice_id", "browser-auto-primary"),
            "voice_label": self.initial_voice_settings.get("voice_label", "Auto English/Hindi (Default)"),
            "language": self.initial_voice_settings.get("language", "Auto-detect"),
            "reply_length": self.initial_voice_settings.get("reply_length", "Short"),
        }

        payload = {
            "call_id": self.call_id,
            "customer_intent": intent,
            "order_id": self.verification.last_referenced_order_id,
            "customer_verified": self.verification.is_verified,
            "resolution_status": resolution,
            "tools_used": list(self.verification.tools_used),
            "handed_off_to_human": self.verification.handoff_details is not None,
            "language": self.detected_language,
            "customer_sentiment": sentiment,
            "voice_settings": voice_summary,
            "initial_voice_settings": init_summary,
            "settings_changes": list(self.settings_changes),
            "call_summary": summary,
            "started_at": self.started_at,
            "ended_at": ended_at,
            "duration_seconds": duration,
            "avg_latency_ms": avg_lat,
            "median_latency_ms": med_lat,
            "transcript": redacted_transcript,
            "tool_logs": list(self.verification.tool_logs),
            "latencies_ms": list(self.latencies_ms),
            "verification_outcome": self.verification.verification_outcome,
            "cancellation_outcome": self.verification.cancellation_outcome,
            "handoff_details": self.verification.handoff_details,
            "ended_reason": self.ended_reason,
        }

        record = CallRepository(db).save_record(self.workspace_id, payload)
        self.saved_to_db = True
        return {
            "call_id": record.call_id,
            "customer_intent": record.customer_intent,
            "order_id": record.order_id,
            "customer_verified": record.customer_verified,
            "resolution_status": record.resolution_status,
            "tools_used": record.tools_used,
            "handed_off_to_human": record.handed_off_to_human,
            "language": record.language,
            "customer_sentiment": record.customer_sentiment,
            "voice_settings": record.voice_settings,
            "call_summary": record.call_summary,
            "duration_seconds": record.duration_seconds,
            "avg_latency_ms": record.avg_latency_ms,
            "median_latency_ms": record.median_latency_ms,
        }
