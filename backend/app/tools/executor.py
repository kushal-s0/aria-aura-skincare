import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set

from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.core.security import redact_phone_digits
from app.policies.brand_policies import (
    check_cod_eligibility,
    check_shipping_fee,
    evaluate_cancellation_eligibility,
    evaluate_damage_eligibility,
    evaluate_return_eligibility,
)
from app.repositories.order_repo import OrderRepository
from app.tools.normalizer import normalize_order_id, normalize_phone_last_four

logger = get_logger(__name__)


@dataclass
class SessionVerificationState:
    verified_orders: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    known_phone_digits: Set[str] = field(default_factory=set)
    # order_id -> True when Aria explicitly asked cancellation confirmation in a prior turn
    pending_cancellation_order_id: Optional[str] = None
    cancellation_confirmed_order_id: Optional[str] = None
    last_referenced_order_id: Optional[str] = None
    verification_outcome: Optional[str] = None
    cancellation_outcome: Optional[str] = None
    handoff_details: Optional[Dict[str, Any]] = None
    tools_used: List[str] = field(default_factory=list)
    tool_logs: List[Dict[str, Any]] = field(default_factory=list)

    @property
    def is_verified(self) -> bool:
        return bool(self.verified_orders)

    def summarize_for_prompt(self) -> str:
        lines = []
        if self.verified_orders:
            for oid, info in self.verified_orders.items():
                lines.append(
                    f"- VERIFIED ORDER: {oid} ({info['item_name']}, status={info['status']}, customer={info['customer_name']})"
                )
        else:
            lines.append("- No order verified yet in this call.")

        if self.pending_cancellation_order_id:
            lines.append(
                f"- AWAITING CUSTOMER CONFIRMATION to cancel {self.pending_cancellation_order_id}. "
                "Do NOT call cancel_order unless the customer just clearly said YES."
            )
        if self.cancellation_confirmed_order_id:
            lines.append(
                f"- Customer explicitly confirmed cancelling {self.cancellation_confirmed_order_id} on this turn. "
                "You may now call cancel_order."
            )
        if self.handoff_details:
            lines.append(f"- Human handoff already created for reason: {self.handoff_details.get('reason')}.")
        return "\n".join(lines)


class ToolExecutor:
    """Server-side authoritative tool executor enforcing verification, confirmation, and brand policies."""

    def __init__(self, db: Session, workspace_id: str, state: SessionVerificationState) -> None:
        self.db = db
        self.workspace_id = workspace_id
        self.state = state
        self.repo = OrderRepository(db)

    def execute(self, tool_name: str, raw_args: Dict[str, Any]) -> Dict[str, Any]:
        started = time.perf_counter()
        if tool_name not in self.state.tools_used:
            self.state.tools_used.append(tool_name)

        try:
            if tool_name == "get_order_details":
                result = self._get_order_details(raw_args)
            elif tool_name == "cancel_order":
                result = self._cancel_order(raw_args)
            elif tool_name == "transfer_to_human":
                result = self._transfer_to_human(raw_args)
            else:
                result = {"success": False, "error": f"Unknown tool: {tool_name}"}
        except Exception as exc:
            logger.exception("Tool execution failed", extra={"extra_fields": {"tool": tool_name}})
            result = {"success": False, "error": "An internal error occurred while executing the tool."}
            _ = exc

        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        safe_args = self._redact_args(tool_name, raw_args)
        safe_result = self._redact_dict(result)

        log_entry = {
            "tool_name": tool_name,
            "arguments": safe_args,
            "result": safe_result,
            "success": bool(result.get("success", False)),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "duration_ms": duration_ms,
        }
        self.state.tool_logs.append(log_entry)
        return result

    def _redact_args(self, tool_name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        safe = dict(args or {})
        if tool_name == "get_order_details" and "phone_last_four" in safe:
            safe["phone_last_four"] = "****"
        return self._redact_dict(safe)

    def _redact_dict(self, data: Dict[str, Any]) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        for k, v in data.items():
            if k == "phone_last_four":
                out[k] = "****"
            elif isinstance(v, str):
                out[k] = redact_phone_digits(v, self.state.known_phone_digits)
            elif isinstance(v, dict):
                out[k] = self._redact_dict(v)
            else:
                out[k] = v
        return out

    def _get_order_details(self, args: Dict[str, Any]) -> Dict[str, Any]:
        raw_oid = str(args.get("order_id") or "")
        raw_digits = str(args.get("phone_last_four") or "")

        order_id = normalize_order_id(raw_oid)
        phone_four = normalize_phone_last_four(raw_digits)

        if phone_four:
            self.state.known_phone_digits.add(phone_four)
        if order_id:
            self.state.last_referenced_order_id = order_id

        if not order_id:
            return {
                "success": False,
                "verified": False,
                "error_code": "INVALID_ORDER_ID",
                "message": "Could not recognize a valid order ID. Ask the customer for their order ID (for example, ORD-101).",
            }
        if not phone_four:
            return {
                "success": False,
                "verified": False,
                "error_code": "INVALID_PHONE_DIGITS",
                "message": "Please provide the exact last 4 digits of the phone number linked to the order.",
            }

        order = self.repo.get_by_order_id(self.workspace_id, order_id)
        # Do NOT disclose whether the order ID exists before phone digits match
        if not order or order.phone_last_four != phone_four:
            self.state.verification_outcome = "FAILED"
            return {
                "success": False,
                "verified": False,
                "error_code": "VERIFICATION_FAILED",
                "message": (
                    "The order ID and last 4 phone digits did not match our records. "
                    "Do not share any order details. Politely ask the customer to re-check and try again."
                ),
            }

        # Verified!
        self.state.known_phone_digits.add(order.phone_last_four)
        self.state.verification_outcome = "VERIFIED"
        order_info = {
            "order_id": order.order_id,
            "customer_name": order.customer_name,
            "item_name": order.item_name,
            "value_inr": order.value_inr,
            "payment_method": order.payment_method,
            "status": order.status,
            "courier": order.courier,
            "tracking_number": order.tracking_number,
            "delivery_notes": order.delivery_notes,
            "days_since_delivery": order.days_since_delivery,
            "hours_since_order": order.hours_since_order,
            "expected_in_days": order.expected_in_days,
        }
        self.state.verified_orders[order.order_id] = order_info

        return {
            "success": True,
            "verified": True,
            "order": order_info,
            "policy_checks": {
                "cancellation": evaluate_cancellation_eligibility(order.status),
                "returns": evaluate_return_eligibility(order.status, order.days_since_delivery),
                "damage": evaluate_damage_eligibility(order.days_since_delivery),
                "shipping": check_shipping_fee(order.value_inr),
                "cod": check_cod_eligibility(order.value_inr),
            },
        }

    def _cancel_order(self, args: Dict[str, Any]) -> Dict[str, Any]:
        raw_oid = str(args.get("order_id") or self.state.last_referenced_order_id or "")
        order_id = normalize_order_id(raw_oid)

        if not order_id:
            return {
                "success": False,
                "cancelled": False,
                "error_code": "INVALID_ORDER_ID",
                "message": "A valid order ID is required to cancel an order.",
            }

        # 1. Server-side check: must be authenticated in THIS active call
        if order_id not in self.state.verified_orders:
            self.state.cancellation_outcome = "BLOCKED_UNVERIFIED"
            return {
                "success": False,
                "cancelled": False,
                "error_code": "NOT_VERIFIED",
                "message": (
                    f"Order {order_id} has not been verified in this call. "
                    "Verify the order ID and last 4 phone digits using get_order_details first."
                ),
            }

        # 2. Fetch live status from DB before checking confirmation so Shipped/Delivered get clear policy refusal
        live_order = self.repo.get_by_order_id(self.workspace_id, order_id)
        if not live_order:
            self.state.cancellation_outcome = "NOT_FOUND"
            return {"success": False, "cancelled": False, "error_code": "NOT_FOUND", "message": "Order not found."}

        if live_order.status == "Cancelled":
            if self.state.cancellation_outcome != "CANCELLED":
                self.state.cancellation_outcome = "ALREADY_CANCELLED"
            self.state.verified_orders[order_id]["status"] = "Cancelled"
            return {
                "success": False,
                "cancelled": False,
                "already_cancelled": True,
                "error_code": "ALREADY_CANCELLED",
                "message": f"Order {order_id} has already been cancelled.",
            }

        # 3. Server-side policy enforcement: status MUST be Processing
        if live_order.status != "Processing":
            self.state.cancellation_outcome = "BLOCKED_BY_STATUS"
            elig = evaluate_cancellation_eligibility(live_order.status)
            return {
                "success": False,
                "cancelled": False,
                "error_code": "STATUS_NOT_CANCELLABLE",
                "current_status": live_order.status,
                "message": elig["reason"],
            }

        # 4. Server-side check: customer MUST have received confirmation question and answered YES
        if self.state.cancellation_confirmed_order_id != order_id:
            self.state.pending_cancellation_order_id = order_id
            self.state.cancellation_outcome = "AWAITING_CONFIRMATION"
            return {
                "success": False,
                "cancelled": False,
                "requires_confirmation": True,
                "error_code": "CONFIRMATION_REQUIRED",
                "message": (
                    f"Cancellation blocked until confirmed by the customer. "
                    f"Repeat order {order_id} ({live_order.item_name}) and explicitly ask: "
                    f"'Would you like me to confirm cancelling order {order_id}?' and wait for a clear yes."
                ),
            }

        # 5. Atomic database transition: Processing -> Cancelled
        updated = self.repo.atomic_cancel_processing_order(self.workspace_id, order_id)
        # Clear confirmation flags immediately to prevent duplicate execution
        self.state.pending_cancellation_order_id = None
        self.state.cancellation_confirmed_order_id = None

        if not updated:
            refreshed = self.repo.get_by_order_id(self.workspace_id, order_id)
            cur_status = refreshed.status if refreshed else "Unknown"
            self.state.cancellation_outcome = "ALREADY_CANCELLED" if cur_status == "Cancelled" else "BLOCKED_BY_STATUS"
            return {
                "success": False,
                "cancelled": False,
                "error_code": "CONCURRENT_STATUS_CHANGE",
                "current_status": cur_status,
                "message": f"Order {order_id} could not be cancelled because its current status is {cur_status}.",
            }

        self.state.verified_orders[order_id]["status"] = "Cancelled"
        self.state.cancellation_outcome = "CANCELLED"
        return {
            "success": True,
            "cancelled": True,
            "order_id": order_id,
            "item_name": updated.item_name,
            "status": updated.status,
            "message": f"Order {order_id} ({updated.item_name}) has been successfully cancelled.",
        }

    def _transfer_to_human(self, args: Dict[str, Any]) -> Dict[str, Any]:
        reason = redact_phone_digits(str(args.get("reason") or "Customer requested human support").strip(), self.state.known_phone_digits)
        summary = redact_phone_digits(str(args.get("summary") or "Follow-up needed by human support.").strip(), self.state.known_phone_digits)

        # Only expose customer name and order details if properly verified in THIS call
        customer_name: Optional[str] = None
        verified_order_id: Optional[str] = None
        verification_status = "Unverified"

        if self.state.verified_orders:
            # Prefer most recently referenced verified order
            oid = (
                self.state.last_referenced_order_id
                if self.state.last_referenced_order_id in self.state.verified_orders
                else next(reversed(self.state.verified_orders))
            )
            order_info = self.state.verified_orders[oid]
            customer_name = order_info.get("customer_name")
            verified_order_id = order_info.get("order_id")
            verification_status = "Verified"
        elif self.state.last_referenced_order_id:
            verified_order_id = self.state.last_referenced_order_id
            verification_status = "Unverified (no private details disclosed)"

        handoff = {
            "customer_name": customer_name,
            "order_id": verified_order_id,
            "reason": reason[:200],
            "summary": summary[:400],
            "verification_status": verification_status,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "simulated": True,
            "notice": "Simulated handoff for demo purposes — no real human agent was contacted.",
        }
        self.state.handoff_details = handoff
        return {
            "success": True,
            "handed_off": True,
            "handoff": handoff,
            "message": (
                "Handoff request created for our Aura Skincare support team. "
                "Let the customer know clearly that their issue details are being forwarded to a human specialist "
                "(do not pretend a real person has already joined the live call)."
            ),
        }
