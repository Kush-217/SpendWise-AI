"""Tests for recurring subscription detection, manual management, and non-destructive status updates."""

from conftest import register_and_get_headers


def test_subscription_auto_detection_and_manual_confirm(client):
    headers, _ = register_and_get_headers(client, "subs@example.com", "SubsPass123")

    # Seed 3 monthly Netflix payments and 3 weekly gym payments
    for dt in ("2026-08-05", "2026-09-05", "2026-10-05"):
        res = client.post(
            "/api/v1/transactions",
            headers=headers,
            json={"txn_date": dt, "description": "UPI/NETFLIX.COM/SUBSCRIPTION", "merchant": "Netflix", "amount": 649.0, "txn_type": "debit"},
        )
        assert res.status_code == 201

    det = client.post("/api/v1/subscriptions/detect", headers=headers)
    assert det.status_code == 200
    items = det.json()["items"]
    assert len(items) == 1
    sub = items[0]
    assert sub["frequency"] == "monthly"
    assert sub["origin"] == "detected"
    assert sub["is_confirmed"] is False
    assert sub["annual_cost"] == round(649.0 * 12, 2)
    assert sub["confidence"] >= 0.7

    # Confirm & mark cancelled manually; re-detection must NOT revert status back to active
    upd = client.put(f"/api/v1/subscriptions/{sub['id']}", headers=headers, json={"is_confirmed": True, "status": "cancelled"})
    assert upd.status_code == 200
    assert upd.json()["status"] == "cancelled"

    client.post("/api/v1/subscriptions/detect", headers=headers)
    subs_after = client.get("/api/v1/subscriptions", headers=headers).json()["items"]
    assert subs_after[0]["status"] == "cancelled"
    assert subs_after[0]["is_confirmed"] is True
