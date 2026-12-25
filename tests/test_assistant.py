"""Tests for AI Financial Assistant local fallback, DB grounding, history, and opt-out."""

from conftest import register_and_get_headers


def test_assistant_answers_with_real_db_numbers_and_respects_toggle(client):
    headers, _ = register_and_get_headers(client, "ai@example.com", "AiPass1234")

    # Status reports unconfigured Gemini gracefully
    st = client.get("/api/v1/assistant/status", headers=headers).json()
    assert st["gemini_configured"] is False

    client.post(
        "/api/v1/transactions",
        headers=headers,
        json={"txn_date": "2026-11-01", "description": "NEFT SALARY", "amount": 50000, "txn_type": "credit"},
    )
    client.post(
        "/api/v1/transactions",
        headers=headers,
        json={"txn_date": "2026-11-04", "description": "UPI/ZOMATO/FOOD", "amount": 2500, "txn_type": "debit"},
    )

    chat = client.post("/api/v1/assistant/chat", headers=headers, json={"message": "Which category costs me the most?"})
    assert chat.status_code == 200
    reply = chat.json()["assistant_message"]
    assert reply["provider"] == "local"
    assert "Food & Dining" in reply["content"]
    assert "2,500.00" in reply["content"]

    hist = client.get("/api/v1/assistant/history", headers=headers).json()
    assert len(hist) == 2

    # Disabling AI in settings blocks chat cleanly without affecting other pages
    client.put("/api/v1/auth/settings", headers=headers, json={"ai_insights_enabled": False})
    assert client.post("/api/v1/assistant/chat", headers=headers, json={"message": "hi"}).status_code == 403
    assert client.get("/api/v1/analytics/dashboard", headers=headers).status_code == 200

    # Clear history
    assert client.delete("/api/v1/assistant/history", headers=headers).status_code == 200
    assert client.get("/api/v1/assistant/history", headers=headers).json() == []
