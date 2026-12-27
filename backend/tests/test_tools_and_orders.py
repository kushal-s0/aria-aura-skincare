from app.services.seed_service import ensure_workspace_seeded
from app.tools.executor import SessionVerificationState, ToolExecutor


def test_verify_ord_101_success(db_session, workspace_headers):
    _headers, ws_id = workspace_headers
    ensure_workspace_seeded(db_session, ws_id)
    state = SessionVerificationState()
    ex = ToolExecutor(db_session, ws_id, state)

    res = ex.execute("get_order_details", {"order_id": "ORD-101", "phone_last_four": "4321"})
    assert res["success"] is True
    assert res["verified"] is True
    assert res["order"]["status"] == "Out for Delivery"
    assert res["order"]["courier"] == "BlueDart"
    assert res["order"]["tracking_number"] == "BD-982103"
    # Log redacts phone digits
    assert state.tool_logs[-1]["arguments"]["phone_last_four"] == "****"


def test_wrong_phone_digits_never_expose_data(db_session, workspace_headers):
    _headers, ws_id = workspace_headers
    state = SessionVerificationState()
    ex = ToolExecutor(db_session, ws_id, state)

    res = ex.execute("get_order_details", {"order_id": "ORD-101", "phone_last_four": "9999"})
    assert res["success"] is False
    assert res["verified"] is False
    assert "order" not in res
    assert "Priya" not in str(res)
    assert "BD-982103" not in str(res)


def test_cancel_ord_103_requires_confirmation_then_persists(client, db_session, workspace_headers):
    headers, ws_id = workspace_headers
    state = SessionVerificationState()
    ex = ToolExecutor(db_session, ws_id, state)

    # Attempt cancel BEFORE verification -> blocked
    blocked_unver = ex.execute("cancel_order", {"order_id": "ORD-103"})
    assert blocked_unver["cancelled"] is False
    assert blocked_unver["error_code"] == "NOT_VERIFIED"

    # Verify ORD-103 with spoken Hindi digits
    ver = ex.execute("get_order_details", {"order_id": "order 103", "phone_last_four": "double one seven seven"})
    assert ver["verified"] is True
    assert ver["order"]["status"] == "Processing"

    # Attempt cancel WITHOUT explicit customer confirmation -> blocked
    blocked_confirm = ex.execute("cancel_order", {"order_id": "ORD-103"})
    assert blocked_confirm["cancelled"] is False
    assert blocked_confirm["error_code"] == "CONFIRMATION_REQUIRED"

    # Simulate server-side confirmed state after Aria asked & customer replied yes
    state.cancellation_confirmed_order_id = "ORD-103"
    cancelled = ex.execute("cancel_order", {"order_id": "ORD-103"})
    assert cancelled["success"] is True
    assert cancelled["cancelled"] is True
    assert cancelled["status"] == "Cancelled"

    # Duplicate cancel attempt is safely blocked
    dup = ex.execute("cancel_order", {"order_id": "ORD-103"})
    assert dup["cancelled"] is False
    assert dup["error_code"] == "ALREADY_CANCELLED"

    # Next API lookup reflects Cancelled status (survives refresh)
    resp = client.get("/api/orders/ORD-103", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["status"] == "Cancelled"

    # Reset Demo Data restores original Processing status
    reset_resp = client.post("/api/workspace/reset-demo", headers=headers)
    assert reset_resp.status_code == 200
    assert reset_resp.json()["orders_restored"] == 6
    after_reset = client.get("/api/orders/ORD-103", headers=headers)
    assert after_reset.json()["status"] == "Processing"


def test_ord_105_shipped_cannot_be_cancelled(db_session, workspace_headers):
    _headers, ws_id = workspace_headers
    state = SessionVerificationState()
    ex = ToolExecutor(db_session, ws_id, state)

    ver = ex.execute("get_order_details", {"order_id": "ORD-105", "phone_last_four": "7345"})
    assert ver["verified"] is True
    state.cancellation_confirmed_order_id = "ORD-105"
    res = ex.execute("cancel_order", {"order_id": "ORD-105"})
    assert res["cancelled"] is False
    assert res["error_code"] == "STATUS_NOT_CANCELLABLE"
    assert "refuse" in res["message"].lower()


def test_damaged_ord_106_triggers_handoff_card(db_session, workspace_headers):
    _headers, ws_id = workspace_headers
    state = SessionVerificationState()
    ex = ToolExecutor(db_session, ws_id, state)

    ex.execute("get_order_details", {"order_id": "ORD-106", "phone_last_four": "2468"})
    res = ex.execute(
        "transfer_to_human",
        {"reason": "Damaged product ORD-106", "summary": "Rose Toner glass bottle arrived cracked; photos requested."},
    )
    assert res["success"] is True
    assert res["handoff"]["customer_name"] == "Imran Khan"
    assert res["handoff"]["order_id"] == "ORD-106"
    assert res["handoff"]["verification_status"] == "Verified"
    assert res["handoff"]["simulated"] is True


def test_unverified_handoff_does_not_disclose_name(db_session, workspace_headers):
    _headers, ws_id = workspace_headers
    state = SessionVerificationState()
    ex = ToolExecutor(db_session, ws_id, state)

    res = ex.execute("transfer_to_human", {"reason": "Unknown policy", "summary": "Asked about store locations."})
    assert res["handoff"]["customer_name"] is None
    assert "Unverified" in res["handoff"]["verification_status"]
