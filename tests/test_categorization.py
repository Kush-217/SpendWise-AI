"""Tests for automatic categorization, user rules, and learned corrections."""

from conftest import register_and_get_headers


def test_keyword_categorization_and_rule_learning(client):
    headers, _ = register_and_get_headers(client, "cat@example.com", "CatPass123")

    # Known Indian merchants auto-categorize accurately
    r1 = client.post(
        "/api/v1/transactions",
        headers=headers,
        json={"txn_date": "2026-11-05", "description": "UPI/SWIGGY/DINNER ORDER", "amount": 540, "txn_type": "debit"},
    )
    assert r1.status_code == 201
    assert r1.json()["category"] == "Food & Dining"

    r2 = client.post(
        "/api/v1/transactions",
        headers=headers,
        json={"txn_date": "2026-11-06", "description": "UPI/NETFLIX.COM/MONTHLY", "amount": 649, "txn_type": "debit"},
    )
    assert r2.json()["category"] == "Subscriptions"

    r3 = client.post(
        "/api/v1/transactions",
        headers=headers,
        json={"txn_date": "2026-11-07", "description": "ACH DR/ZERODHA COIN/SIP", "amount": 10000, "txn_type": "debit"},
    )
    assert r3.json()["category"] == "Investments"

    # Unknown merchant gets corrected with save_rule=True
    r4 = client.post(
        "/api/v1/transactions",
        headers=headers,
        json={"txn_date": "2026-11-08", "description": "POS/ACME SPECIALTY", "amount": 1200, "txn_type": "debit"},
    )
    assert r4.json()["category"] == "Other"
    txn_id = r4.json()["id"]

    upd = client.put(
        f"/api/v1/transactions/{txn_id}",
        headers=headers,
        json={"category": "Education", "save_rule": True},
    )
    assert upd.status_code == 200
    assert upd.json()["category"] == "Education"
    assert upd.json()["category_source"] == "user"

    # Subsequent transaction from same merchant uses learned user rule automatically
    r5 = client.post(
        "/api/v1/transactions",
        headers=headers,
        json={"txn_date": "2026-11-15", "description": "POS/ACME SPECIALTY", "amount": 800, "txn_type": "debit"},
    )
    assert r5.json()["category"] == "Education"
    assert r5.json()["category_source"] == "user_rule"
