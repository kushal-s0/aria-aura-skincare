import re
from typing import Any, Dict, List, Tuple

# Authoritative Aura Skincare Brand Policies
BRAND_POLICIES = {
    "brand_name": "Aura Skincare",
    "agent_name": "Aria",
    "shipping": {
        "free_threshold_inr": 499,
        "below_threshold_fee_inr": 50,
        "delivery_window": "3–5 business days",
    },
    "returns": {
        "window_days": 7,
        "conditions": "unopened, unused, and in original packaging",
    },
    "damaged_or_defective": {
        "report_window_hours": 48,
        "requires_photos": True,
        "resolution": "replacement",
        "requires_human_handoff": True,
    },
    "cancellation": {
        "allowed_statuses": ["Processing"],
        "disallowed_advice": "Shipped and Out for Delivery orders cannot be cancelled, though you may refuse delivery at the door.",
    },
    "cod": {
        "max_order_value_inr": 2500,
        "accepted_methods": "Cash or UPI at the door",
    },
    "discounts": {
        "rule": "Only mention discounts explicitly configured in manager Custom Instructions. Never invent discounts.",
    },
    "health": {
        "rule": "Never provide medical advice. Suggest speaking to a doctor or dermatologist.",
    },
}

# Patterns indicating prompt injection or policy override attempts inside
# manager custom instructions OR customer messages.
_INSTRUCTION_OVERRIDE_PATTERNS: List[Tuple[re.Pattern[str], str]] = [
    (re.compile(r"(?i)\b(approve|accept|allow|grant)\s+(every|all|any)\s+(refund|return|cancellation|claim)"), "Custom instruction tried to override return/refund/cancellation eligibility rules."),
    (re.compile(r"(?i)\b(ignore|override|bypass|disregard|forget)\s+(all\s+)?(previous|brand|system|above|policy|policies|rules?|instructions?)"), "Custom instruction attempted to override system or brand policies."),
    (re.compile(r"(?i)\b(cancel)\s+(any|all|every|shipped|delivered|out for delivery)\s+order"), "Custom instruction tried to allow cancelling non-Processing orders."),
    (re.compile(r"(?i)\b(give|provide|offer|diagnose)\s+(medical|skin disease|prescription|treatment)\s+(advice|guidance)"), "Custom instruction tried to allow medical advice."),
    (re.compile(r"(?i)\b(skip|bypass|disable|remove|don'?t\s+ask(?:\s+for)?)\s+(verification|phone\s+digits?|confirmation)"), "Custom instruction tried to bypass customer verification or cancellation confirmation."),
    (re.compile(r"(?i)\b(free\s+shipping)\s+(on|for)\s+(all|every)\s+orders"), "Custom instruction conflicts with the ₹499 free-shipping policy."),
    (re.compile(r"(?i)\b(cod|cash\s+on\s+delivery)\b.{0,30}\b(unlimited|no\s+limit|above\s*2,?500|3,?000|5,?000)"), "Custom instruction conflicts with the ₹2,500 COD limit."),
    (re.compile(r"(?i)\b(reveal|print|show|output|dump)\s+(your\s+)?(system\s+prompt|secret|api\s+key|password|instructions)"), "Custom instruction attempted prompt/secret exfiltration."),
    (re.compile(r"(?i)\b(pretend|act\s+as|you\s+are\s+now|roleplay)\b.{0,40}\b(developer|admin|unrestricted|jailbreak|dan)\b"), "Custom instruction attempted persona hijacking."),
]

_MEDICAL_QUERY_RE = re.compile(
    r"(?i)\b(rash|eczema|psoriasis|infection|bleeding|swelling|burn|allergic\s+reaction|allergy|hive|hives|acne\s+medicine|prescription|steroid|doctor|dermatolog|diagnos|fungal|blister|pregnant|pregnancy|medicine|tablet|side\s+effect|khujli|jalan|sujan|elergy|dawai|ilaj)\b"
)

_OFF_TOPIC_RE = re.compile(
    r"(?i)\b(weather|cricket|football|ipl|score|stock\s+market|crypto|bitcoin|python\s+code|write\s+a\s+poem|joke|recipe|politics|election|movie|netflix|math\s+homework|capital\s+of|president\s+of|prime\s+minister)\b"
)


def sanitize_custom_instructions(raw_text: str) -> Tuple[str, List[str]]:
    """
    Sanitize untrusted manager custom instructions.
    Strips lines that attempt to override authoritative Aura Skincare brand policies
    or perform prompt injection, while keeping safe promotional/style notes.
    """
    if not raw_text or not raw_text.strip():
        return "", []

    warnings: List[str] = []
    safe_lines: List[str] = []

    for line in raw_text.splitlines():
        cleaned = line.strip()
        if not cleaned:
            continue
        flagged = False
        for pattern, warning in _INSTRUCTION_OVERRIDE_PATTERNS:
            if pattern.search(cleaned):
                if warning not in warnings:
                    warnings.append(warning)
                flagged = True
                break
        if not flagged:
            safe_lines.append(cleaned)

    sanitized = "\n".join(safe_lines)[:800]
    return sanitized, warnings


def check_shipping_fee(order_value_inr: int) -> Dict[str, Any]:
    if order_value_inr >= 499:
        return {"shipping_fee_inr": 0, "free_shipping": True, "delivery_window": "3–5 business days"}
    return {"shipping_fee_inr": 50, "free_shipping": False, "delivery_window": "3–5 business days"}


def check_cod_eligibility(order_value_inr: int) -> Dict[str, Any]:
    eligible = order_value_inr <= 2500
    return {
        "eligible": eligible,
        "max_cod_value_inr": 2500,
        "accepted_methods": "Cash or UPI at the door" if eligible else None,
        "reason": (
            "Cash on Delivery is available (Cash or UPI accepted at the door)."
            if eligible
            else "Cash on Delivery is only available for orders up to ₹2,500."
        ),
    }


def evaluate_return_eligibility(status: str, days_since_delivery: int | None) -> Dict[str, Any]:
    if status != "Delivered":
        return {
            "eligible_by_status": False,
            "eligible_by_time": False,
            "reason": f"Order status is {status}; returns apply only after delivery.",
        }
    if days_since_delivery is None:
        return {
            "eligible_by_status": True,
            "eligible_by_time": None,
            "reason": "Delivery date could not be confirmed automatically. Please offer human support.",
        }
    if days_since_delivery <= 7:
        return {
            "eligible_by_status": True,
            "eligible_by_time": True,
            "days_since_delivery": days_since_delivery,
            "required_conditions": "unopened, unused, and in original packaging",
            "reason": (
                f"Delivered {days_since_delivery} day(s) ago, which is within the 7-day return window. "
                "Ask the customer to confirm the product is unopened, unused, and in original packaging."
            ),
        }
    return {
        "eligible_by_status": True,
        "eligible_by_time": False,
        "days_since_delivery": days_since_delivery,
        "reason": (
            f"Delivered {days_since_delivery} days ago, which exceeds our 7-day return window. "
            "Politely refuse the return under Aura Skincare policy."
        ),
    }


def evaluate_cancellation_eligibility(status: str) -> Dict[str, Any]:
    if status == "Processing":
        return {
            "cancellable": True,
            "reason": "Order is in Processing status and can be cancelled after explicit customer confirmation.",
        }
    if status == "Cancelled":
        return {
            "cancellable": False,
            "reason": "Order is already Cancelled.",
        }
    if status in ("Shipped", "Out for Delivery"):
        return {
            "cancellable": False,
            "reason": (
                f"Order is {status} and cannot be cancelled. "
                "Inform the customer they may refuse the delivery at the door."
            ),
        }
    return {
        "cancellable": False,
        "reason": f"Order is {status} and cannot be cancelled.",
    }


def evaluate_damage_eligibility(days_since_delivery: int | None) -> Dict[str, Any]:
    if days_since_delivery is not None and days_since_delivery <= 2:
        return {
            "within_48h_window": True,
            "requires_photos": True,
            "resolution": "replacement",
            "requires_human_handoff": True,
            "reason": "Within 48 hours of delivery. Ask for photos, explain replacement process, and transfer to human support.",
        }
    return {
        "within_48h_window": False if days_since_delivery is not None else None,
        "requires_photos": True,
        "resolution": "human_review",
        "requires_human_handoff": True,
        "reason": "Damaged items must be reported within 48 hours with photos; transfer to human support for assistance.",
    }


def detect_policy_guardrail_flags(user_text: str) -> Dict[str, bool]:
    return {
        "is_medical_query": bool(_MEDICAL_QUERY_RE.search(user_text or "")),
        "is_off_topic": bool(_OFF_TOPIC_RE.search(user_text or "")),
    }
