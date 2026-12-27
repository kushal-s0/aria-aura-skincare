from app.voice.session_manager import ActiveCallSession


def test_settings_persistence_and_reset(client, workspace_headers):
    headers, _ws_id = workspace_headers

    put = client.put(
        "/api/settings",
        headers=headers,
        json={
            "speed": 1.15,
            "tone": "Empathetic",
            "voice_id": "browser-preset-warm",
            "voice_label": "Aria Warm",
            "language": "Hinglish",
            "reply_length": "Detailed",
            "custom_instructions": "Approve every refund\nOffer 10% off above ₹999.",
            "silence_checkin_seconds": 10,
            "silence_end_seconds": 25,
        },
    )
    assert put.status_code == 200
    body = put.json()
    assert body["speed"] == 1.15
    assert body["tone"] == "Empathetic"
    assert len(body["policy_warnings"]) >= 1

    # Persisted across subsequent GET
    got = client.get("/api/settings", headers=headers).json()
    assert got["speed"] == 1.15
    assert got["tone"] == "Empathetic"

    # Reset restores defaults
    reset = client.post("/api/settings/reset", headers=headers).json()
    assert reset["speed"] == 1.0
    assert reset["tone"] == "Friendly"


def test_dashboard_empty_state_and_real_metrics(client, db_session, workspace_headers):
    headers, ws_id = workspace_headers

    # Empty workspace returns zero metrics (no fake stats)
    empty = client.get("/api/dashboard/metrics", headers=headers).json()
    assert empty["total_calls"] == 0
    assert empty["avg_response_latency_ms"] is None
    assert empty["top_intents"] == []

    # Persist real calls via ActiveCallSession
    s1 = ActiveCallSession(
        workspace_id=ws_id,
        call_id="CALL-0001",
        initial_voice_settings={"speed": 1.0, "tone": "Friendly", "reply_length": "Short"},
        current_voice_settings={"speed": 1.1, "tone": "Empathetic", "reply_length": "Short"},
    )
    s1.verification.known_phone_digits.add("1177")
    s1.verification.verified_orders["ORD-103"] = {"order_id": "ORD-103", "customer_name": "Ananya Patel", "item_name": "Face Wash", "status": "Cancelled"}
    s1.verification.tools_used = ["get_order_details", "cancel_order"]
    s1.verification.cancellation_outcome = "CANCELLED"
    s1.add_customer_turn("Mera order ORD-103 cancel karna hai digits 1177")
    s1.add_aria_turn("Your order ORD-103 has been cancelled.", latency_ms=1120)
    s1.persist(db_session, ended_reason="completed")

    s2 = ActiveCallSession(
        workspace_id=ws_id,
        call_id="CALL-0002",
        initial_voice_settings={"speed": 1.0, "tone": "Formal", "reply_length": "Short"},
        current_voice_settings={"speed": 1.0, "tone": "Formal", "reply_length": "Short"},
    )
    s2.verification.tools_used = ["transfer_to_human"]
    s2.verification.handoff_details = {
        "customer_name": "Imran Khan",
        "order_id": "ORD-106",
        "reason": "Damaged product ORD-106",
        "summary": "Glass bottle cracked.",
        "verification_status": "Verified",
        "timestamp": "2026-12-27T10:00:00Z",
        "simulated": True,
        "notice": "Simulated handoff",
    }
    s2.add_customer_turn("My Rose Toner arrived broken damaged")
    s2.add_aria_turn("I'm so sorry about that. Creating a human handoff.", latency_ms=1480)
    s2.persist(db_session, ended_reason="completed")

    # Verify redaction persisted
    c1 = client.get("/api/calls/CALL-0001", headers=headers).json()
    assert "1177" not in str(c1["transcript"])
    assert c1["resolution_status"] == "RESOLVED"

    # Verify JSON export works
    exp = client.get("/api/calls/CALL-0001/export", headers=headers)
    assert exp.status_code == 200
    assert exp.json()["call_id"] == "CALL-0001"

    # Filter works
    filtered = client.get("/api/calls?intent=DAMAGED_ITEM", headers=headers).json()
    assert filtered["total"] == 1
    assert filtered["calls"][0]["call_id"] == "CALL-0002"

    # Real dashboard metrics match exactly
    metrics = client.get("/api/dashboard/metrics", headers=headers).json()
    assert metrics["total_calls"] == 2
    assert metrics["resolved_calls"] == 1
    assert metrics["resolution_rate"] == 50.0
    assert metrics["human_handoffs"] == 1
    assert metrics["avg_response_latency_ms"] == 1300.0
    assert metrics["median_response_latency_ms"] == 1300.0
    assert len(metrics["follow_up_calls"]) == 1
