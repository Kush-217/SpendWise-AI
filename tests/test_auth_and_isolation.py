"""Tests for authentication, password security, settings, and strict user data isolation."""

from conftest import register_and_get_headers


def test_register_login_me_and_password_change(client):
    headers, user = register_and_get_headers(client, "alice@example.com", "AlicePass1", "Alice Rao")
    assert user["email"] == "alice@example.com"
    assert user["currency"] == "INR"

    # Duplicate email rejected
    dup = client.post(
        "/api/v1/auth/register",
        json={"email": "alice@example.com", "full_name": "Alice 2", "password": "AlicePass1", "currency": "INR"},
    )
    assert dup.status_code == 409

    # Wrong password rejected
    bad = client.post("/api/v1/auth/login", json={"email": "alice@example.com", "password": "wrong"})
    assert bad.status_code == 401

    # Login succeeds
    ok = client.post("/api/v1/auth/login", json={"email": "alice@example.com", "password": "AlicePass1"})
    assert ok.status_code == 200
    assert "access_token" in ok.json()

    # Profile & settings update
    prof = client.put("/api/v1/auth/profile", headers=headers, json={"occupation": "Data Analyst", "monthly_income_target": 120000})
    assert prof.status_code == 200
    assert prof.json()["occupation"] == "Data Analyst"

    # Change password
    cp = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": "AlicePass1", "new_password": "NewAlicePass2"},
    )
    assert cp.status_code == 200

    # Old password no longer works, new one does
    assert client.post("/api/v1/auth/login", json={"email": "alice@example.com", "password": "AlicePass1"}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"email": "alice@example.com", "password": "NewAlicePass2"}).status_code == 200


def test_unauthorized_access_blocked(client):
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/transactions").status_code == 401
    assert client.get("/api/v1/analytics/dashboard").status_code == 401


def test_weak_password_rejected(client):
    res = client.post(
        "/api/v1/auth/register",
        json={"email": "weak@example.com", "full_name": "Weak", "password": "onlyletters", "currency": "INR"},
    )
    assert res.status_code == 422


def test_strict_user_data_isolation(client):
    headers_a, _ = register_and_get_headers(client, "usera@example.com", "UserAPass1", "User A")
    headers_b, _ = register_and_get_headers(client, "userb@example.com", "UserBPass1", "User B")

    # User A creates transaction, subscription, budget, savings goal
    t = client.post(
        "/api/v1/transactions",
        headers=headers_a,
        json={"txn_date": "2026-11-10", "description": "UPI/SWIGGY/DINNER", "amount": 550.0, "txn_type": "debit"},
    )
    assert t.status_code == 201
    txn_id = t.json()["id"]

    s = client.post(
        "/api/v1/subscriptions",
        headers=headers_a,
        json={"name": "Netflix", "merchant": "Netflix", "amount": 649, "frequency": "monthly"},
    )
    assert s.status_code == 201
    sub_id = s.json()["id"]

    g = client.post(
        "/api/v1/savings-goals",
        headers=headers_a,
        json={"title": "Emergency", "target_amount": 100000, "current_amount": 10000},
    )
    assert g.status_code == 201
    goal_id = g.json()["id"]

    # User B sees NONE of User A's records and cannot mutate/delete them
    assert client.get("/api/v1/transactions", headers=headers_b).json()["total"] == 0
    assert client.delete(f"/api/v1/transactions/{txn_id}", headers=headers_b).status_code == 404
    assert client.put(f"/api/v1/transactions/{txn_id}", headers=headers_b, json={"amount": 1.0}).status_code == 404
    assert client.get("/api/v1/subscriptions", headers=headers_b).json()["summary"]["total_count"] == 0
    assert client.delete(f"/api/v1/subscriptions/{sub_id}", headers=headers_b).status_code == 404
    assert client.get("/api/v1/savings-goals", headers=headers_b).json()["summary"]["total_goals"] == 0
    assert client.delete(f"/api/v1/savings-goals/{goal_id}", headers=headers_b).status_code == 404
    assert client.get("/api/v1/analytics/dashboard", headers=headers_b).json()["summary"]["total_balance"] == 0.0
