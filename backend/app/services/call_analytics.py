import re
from typing import Any, Dict, List, Optional

from app.core.security import redact_phone_digits

_INTENT_KEYWORDS = [
    ("DAMAGED_ITEM", ["damaged", "broken", "cracked", "leaked", "defective", "shattered", "toota", "toot", "kharaab", "kharab"]),
    ("CANCEL_ORDER", ["cancel", "cancellation", "radd", "cancel karna", "cancel kardo"]),
    ("RETURN_REFUND", ["return", "refund", "exchange", "replace", "wapas", "wapasi", "paisa wapas"]),
    ("MEDICAL_ADVICE", ["rash", "allergy", "allergic", "eczema", "infection", "doctor", "dermatologist", "burn", "khujli", "jalan"]),
    ("HUMAN_HANDOFF", ["human", "agent", "manager", "representative", "person", "insaan", "real agent"]),
    ("ORDER_STATUS", ["status", "track", "tracking", "where is my", "delivery", "kahan hai", "kab aayega", "kab milega", "out for delivery"]),
    ("SHIPPING_POLICY", ["shipping", "delivery fee", "free shipping", "how many days"]),
    ("COD_POLICY", ["cod", "cash on delivery", "upi at the door"]),
    ("DISCOUNT_INQUIRY", ["discount", "offer", "coupon", "promo", "sale"]),
]

_POSITIVE_WORDS = {"thank", "thanks", "dhanyavaad", "shukriya", "great", "awesome", "perfect", "helpful", "good", "nice", "appreciate"}
_NEGATIVE_WORDS = {"angry", "frustrated", "bad", "worst", "terrible", "broken", "damaged", "delay", "late", "disappointed", "unhappy", "gussa", "kharab", "bakwas", "toota"}


def classify_intent(transcript: List[Dict[str, Any]], tools_used: List[str], handoff: Optional[Dict[str, Any]]) -> str:
    customer_text = " ".join(
        str(m.get("text", "")).lower() for m in transcript if m.get("speaker") == "customer"
    )
    if handoff:
        reason = str(handoff.get("reason", "")).lower()
        if any(k in reason for k in ("damage", "broken", "defect", "leak", "crack")):
            return "DAMAGED_ITEM"
        if any(k in reason for k in ("human", "request", "agent")):
            return "HUMAN_HANDOFF"
    if "cancel_order" in tools_used:
        return "CANCEL_ORDER"
    for intent, keywords in _INTENT_KEYWORDS:
        if any(kw in customer_text for kw in keywords):
            return intent
    if "get_order_details" in tools_used:
        return "ORDER_STATUS"
    if "transfer_to_human" in tools_used:
        return "HUMAN_HANDOFF"
    return "GENERAL_INQUIRY"


def classify_sentiment(transcript: List[Dict[str, Any]]) -> str:
    customer_text = " ".join(
        str(m.get("text", "")).lower() for m in transcript if m.get("speaker") == "customer"
    )
    words = set(re.findall(r"[a-z]+", customer_text))
    pos = len(words.intersection(_POSITIVE_WORDS))
    neg = len(words.intersection(_NEGATIVE_WORDS))
    if neg > pos:
        return "NEGATIVE"
    if pos > neg:
        return "POSITIVE"
    return "NEUTRAL"


def determine_resolution_status(
    tools_used: List[str],
    handoff: Optional[Dict[str, Any]],
    cancellation_outcome: Optional[str],
    ended_reason: str,
    customer_turns: int,
) -> str:
    if customer_turns == 0:
        return "ABANDONED"
    if handoff is not None:
        return "ESCALATED"
    if cancellation_outcome == "CANCELLED":
        return "RESOLVED"
    if ended_reason in ("silence_timeout", "provider_error", "disconnected"):
        return "NEEDS_FOLLOW_UP"
    if cancellation_outcome in ("AWAITING_CONFIRMATION", "BLOCKED_UNVERIFIED"):
        return "NEEDS_FOLLOW_UP"
    if "get_order_details" in tools_used or customer_turns >= 1:
        return "RESOLVED"
    return "NEEDS_FOLLOW_UP"


def build_event_based_summary(
    intent: str,
    order_id: Optional[str],
    verified: bool,
    tools_used: List[str],
    verification_outcome: Optional[str],
    cancellation_outcome: Optional[str],
    handoff: Optional[Dict[str, Any]],
    ended_reason: str,
    known_digits: set[str],
    customer_turns: int,
) -> str:
    """
    Generate a factual call summary directly from actual recorded call events
    rather than relying solely on unverified model prose.
    """
    if customer_turns == 0:
        return f"Call ended without customer speech (reason: {ended_reason})."

    parts: List[str] = [f"Primary intent: {intent.replace('_', ' ').title()}."]

    if order_id:
        ver_str = "verified" if verified else (verification_outcome or "unverified").lower().replace("_", " ")
        parts.append(f"Order referenced: {order_id} ({ver_str}).")
    elif verification_outcome == "FAILED":
        parts.append("Order verification failed (details were withheld).")

    if cancellation_outcome == "CANCELLED":
        parts.append(f"Order {order_id} was cancelled after explicit customer confirmation.")
    elif cancellation_outcome == "BLOCKED_BY_STATUS":
        parts.append("Cancellation was refused under brand policy (only Processing orders can be cancelled).")
    elif cancellation_outcome == "AWAITING_CONFIRMATION":
        parts.append("Cancellation confirmation was requested but call ended before final confirmation.")
    elif cancellation_outcome == "ALREADY_CANCELLED":
        parts.append("Order was already cancelled prior to this request.")

    if handoff:
        parts.append(f"Simulated handoff created: {handoff.get('reason', 'Human support requested')}.")
    elif tools_used:
        parts.append(f"Tools executed: {', '.join(tools_used)}.")

    if ended_reason == "silence_timeout":
        parts.append("Call ended politely after extended silence.")
    elif ended_reason == "max_duration":
        parts.append("Call reached maximum demo duration limit.")
    elif ended_reason == "provider_error":
        parts.append("Call experienced an upstream AI/speech provider error.")

    return redact_phone_digits(" ".join(parts), known_digits)
