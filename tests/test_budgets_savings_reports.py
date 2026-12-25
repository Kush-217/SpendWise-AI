"""Tests for budgets, savings goals, and CSV/PDF financial reports."""

from conftest import register_and_get_headers


def test_budgets_savings_and_report_exports(client):
    headers, _ = register_and_get_headers(client, "rep@example.com", "RepPass123")

    client.post(
        "/api/v1/transactions",
        headers=headers,
        json={"txn_date": "2026-11-01", "description": "NEFT CR-SALARY", "amount": 80000, "txn_type": "credit"},
    )
    client.post(
        "/api/v1/transactions",
        headers=headers,
        json={"txn_date": "2026-11-05", "description": "UPI/SWIGGY/DINNER", "amount": 4500, "txn_type": "debit"},
    )
    # Formula-injection payload test inside description
    client.post(
        "/api/v1/transactions",
        headers=headers,
        json={"txn_date": "2026-11-06", "description": "=CMD|'/C calc'!A0", "amount": 500, "txn_type": "debit"},
    )

    # Budget threshold exceeded check
    b = client.put(
        "/api/v1/budgets",
        headers=headers,
        json={"month": "2026-11", "category": "Food & Dining", "limit_amount": 4000, "alert_threshold": 80},
    )
    assert b.status_code == 200
    assert b.json()["alert_level"] == "exceeded"
    assert b.json()["utilization_pct"] == 112.5

    # Savings goals CRUD + contribute
    g = client.post(
        "/api/v1/savings-goals",
        headers=headers,
        json={"title": "Laptop", "target_amount": 100000, "current_amount": 80000},
    )
    assert g.status_code == 201
    gid = g.json()["id"]
    c = client.post(f"/api/v1/savings-goals/{gid}/contribute", headers=headers, json={"amount": 25000})
    assert c.status_code == 200
    assert c.json()["status"] == "completed"
    assert c.json()["progress_pct"] == 100.0

    # Reports preview + CSV (formula-safe!) + PDF bytes
    for rtype in ("monthly", "annual", "category", "subscriptions", "income_vs_expense"):
        prev = client.get(f"/api/v1/reports/preview?report_type={rtype}&month=2026-11&year=2026", headers=headers)
        assert prev.status_code == 200

    csv_resp = client.get("/api/v1/reports/export/csv?report_type=monthly&month=2026-11", headers=headers)
    assert csv_resp.status_code == 200
    csv_text = csv_resp.content.decode("utf-8-sig")
    assert "'=CMD|" in csv_text  # Neutralized formula injection

    pdf_resp = client.get("/api/v1/reports/export/pdf?report_type=monthly&month=2026-11", headers=headers)
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF-")
