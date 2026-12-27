from app.core.security import redact_phone_digits


def test_workspace_isolation(client):
    ws1 = client.post("/api/workspace/bootstrap").json()
    ws2 = client.post("/api/workspace/bootstrap").json()
    h1 = {"X-Workspace-Id": ws1["workspace_id"], "X-Workspace-Token": ws1["workspace_token"]}
    h2 = {"X-Workspace-Id": ws2["workspace_id"], "X-Workspace-Token": ws2["workspace_token"]}

    assert ws1["workspace_id"] != ws2["workspace_id"]

    # Update settings in workspace 1
    client.put(
        "/api/settings",
        headers=h1,
        json={
            "speed": 1.25,
            "tone": "Formal",
            "voice_id": "browser-auto-primary",
            "voice_label": "Auto",
            "language": "Hindi",
            "reply_length": "Detailed",
            "custom_instructions": "10% off above 999",
            "silence_checkin_seconds": 15,
            "silence_end_seconds": 30,
        },
    )

    # Workspace 2 must still have defaults and cannot see workspace 1 settings
    s2 = client.get("/api/settings", headers=h2).json()
    assert s2["speed"] == 1.0
    assert s2["tone"] == "Friendly"
    assert s2["custom_instructions"] == ""

    # Forged workspace token must be rejected
    bad_headers = {"X-Workspace-Id": ws1["workspace_id"], "X-Workspace-Token": ws2["workspace_token"]}
    assert client.get("/api/orders", headers=bad_headers).status_code == 401


def test_phone_digit_redaction_preserves_prices_and_ids():
    raw = "Order ORD-101 worth ₹699 with tracking BD-982103 verified using digits 4321 and 4 3 2 1 in 2026."
    redacted = redact_phone_digits(raw, {"4321"})
    assert "4321" not in redacted
    assert "4 3 2 1" not in redacted
    assert "ORD-101" in redacted
    assert "₹699" in redacted
    assert "BD-982103" in redacted
    assert "2026" in redacted
