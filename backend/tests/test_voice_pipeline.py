from unittest.mock import AsyncMock, patch

from app.core.exceptions import ProviderError


def test_websocket_full_call_barge_in_silence_and_live_settings(client, workspace_headers):
    headers, _ws_id = workspace_headers

    async def fake_llm(messages, reply_length, tool_dispatcher, max_tool_rounds=3):
        last_user = next(m["content"] for m in reversed(messages) if m["role"] == "user")
        if "4321" in last_user:
            res = tool_dispatcher("get_order_details", {"order_id": "ORD-101", "phone_last_four": "4321"})
            assert res["verified"] is True
            return "Your Vitamin C Serum order ORD-101 is Out for Delivery via BlueDart, expected by 6 PM today.", "mock-groq"
        return "Hello! Happy to help with Aura Skincare.", "mock-groq"

    with patch("app.api.ws_voice.GroqLLMService.generate_reply_with_tools", new=AsyncMock(side_effect=fake_llm)):
        with client.websocket_connect("/ws/voice") as ws:
            ws.send_json(
                {
                    "type": "init",
                    "workspace_id": headers["X-Workspace-Id"],
                    "workspace_token": headers["X-Workspace-Token"],
                }
            )
            ready = ws.receive_json()
            assert ready["type"] == "session_ready"
            call_id = ready["call_id"]
            assert ws.receive_json()["type"] == "state"

            # Live settings update mid-call
            ws.send_json({"type": "settings_update", "settings": {"speed": 1.2, "tone": "Formal"}})
            upd = ws.receive_json()
            assert upd["type"] == "settings_updated"
            assert upd["settings"]["speed"] == 1.2
            assert upd["settings"]["tone"] == "Formal"

            # Customer asks for ORD-101
            ws.send_json({"type": "text_turn", "text": "Check ORD-101 phone digits 4321"})
            events = []
            for _ in range(10):
                ev = ws.receive_json()
                events.append(ev)
                if ev["type"] == "state" and ev.get("state") == "speaking":
                    break
            assert any(e["type"] == "tool_event" for e in events)
            assert any(e["type"] == "aria_response" and "Out for Delivery" in e["text"] for e in events)

            # Report client-measured EOS -> first audio latency
            ws.send_json({"type": "client_latency", "latency_ms": 940})

            # Barge-in interrupts current speech cleanly
            ws.send_json({"type": "barge_in"})
            cancelled = ws.receive_json()
            assert cancelled["type"] == "cancelled"
            assert ws.receive_json()["state"] == "listening"

            # Silence check-in happens ONCE
            ws.send_json({"type": "silence_timeout", "stage": "checkin"})
            checkin = ws.receive_json()
            assert checkin["type"] == "aria_prompt"
            assert checkin["kind"] == "silence_checkin"
            assert ws.receive_json()["state"] == "speaking"

            # Second silence end ends call politely and persists
            ws.send_json({"type": "silence_timeout", "stage": "end"})
            ended = ws.receive_json()
            assert ended["type"] == "force_end"
            assert ended["reason"] == "silence_timeout"

            # Verify persisted record in call history
            saved = client.get(f"/api/calls/{call_id}", headers=headers).json()
            assert saved["customer_verified"] is True
            assert saved["order_id"] == "ORD-101"
            assert "4321" not in str(saved["transcript"])
            assert saved["avg_latency_ms"] == 940.0
            assert len(saved["settings_changes"]) == 1


def test_websocket_provider_error_reports_actionable_message(client, workspace_headers):
    headers, _ws_id = workspace_headers

    err = ProviderError(provider="groq_llm", message="Groq free-tier rate limit reached.", retryable=True, quota_exceeded=True)
    with patch("app.api.ws_voice.GroqLLMService.generate_reply_with_tools", new=AsyncMock(side_effect=err)):
        with client.websocket_connect("/ws/voice") as ws:
            ws.send_json(
                {
                    "type": "init",
                    "workspace_id": headers["X-Workspace-Id"],
                    "workspace_token": headers["X-Workspace-Token"],
                }
            )
            ws.receive_json()  # session_ready
            ws.receive_json()  # state speaking

            ws.send_json({"type": "text_turn", "text": "Hello Aria"})
            got_err = False
            for _ in range(8):
                ev = ws.receive_json()
                if ev["type"] == "error":
                    got_err = True
                    assert "rate limit" in ev["message"].lower()
                    break
            assert got_err is True
