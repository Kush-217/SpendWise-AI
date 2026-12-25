"""Deep audit tests: CSV fixture files, concurrent confirm safety, ML categorization,
weekly/yearly subscription detection, missing-month forecasting, anomaly edge cases,
and Gemini digit redaction.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from conftest import register_and_get_headers

from app.database import SessionLocal
from app.models import Transaction, User
from app.services.categorizer import CategorizationEngine
from app.services.gemini_service import _redact_numeric_ids, build_sanitized_financial_context

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "csv"


def test_all_synthetic_csv_fixture_files_parse_cleanly(client):
    headers, _ = register_and_get_headers(client, "fixtures@example.com", "FixPass123")
    expected_valid = {
        "hdfc_synthetic.csv": 3,
        "icici_synthetic.csv": 3,
        "sbi_synthetic.csv": 2,
        "axis_synthetic.csv": 3,
        "kotak_synthetic.csv": 2,
        "generic_synthetic.csv": 2,
    }
    for fname, valid_count in expected_valid.items():
        path = FIXTURES_DIR / fname
        assert path.exists(), f"Missing fixture {fname}"
        res = client.post(
            "/api/v1/imports/preview",
            headers=headers,
            files={"file": (fname, path.read_bytes(), "text/csv")},
        )
        assert res.status_code == 200, f"{fname}: {res.text}"
        data = res.json()
        assert data["valid_count"] == valid_count, f"{fname}: expected {valid_count}, got {data}"


def test_concurrent_confirm_prevents_double_import(client):
    headers, _ = register_and_get_headers(client, "race@example.com", "RacePass123")
    csv_bytes = (FIXTURES_DIR / "axis_synthetic.csv").read_bytes()
    prev = client.post(
        "/api/v1/imports/preview",
        headers=headers,
        files={"file": ("axis.csv", csv_bytes, "text/csv")},
    )
    assert prev.status_code == 200
    imp_id = prev.json()["import_id"]

    def _confirm():
        return client.post(f"/api/v1/imports/{imp_id}/confirm", headers=headers, json={"skip_duplicates": True})

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: _confirm(), range(2)))

    codes = sorted(r.status_code for r in results)
    assert codes == [200, 409], f"Expected one 200 and one 409, got {codes}"
    assert client.get("/api/v1/transactions", headers=headers).json()["total"] == 3


def test_tfidf_multinomial_nb_ml_fallback_and_recategorize_auto(client):
    headers, user_data = register_and_get_headers(client, "nbml@example.com", "NbmlPass123")

    # Seed 14 manually corrected transactions across 2 distinct custom non-keyword vocabularies
    samples = [
        ("Zorvax Module One", "Education"),
        ("Zorvax Module Two", "Education"),
        ("Zorvax Module Three", "Education"),
        ("Zorvax Module Four", "Education"),
        ("Zorvax Module Five", "Education"),
        ("Zorvax Module Six", "Education"),
        ("Zorvax Module Seven", "Education"),
        ("Plintex Care One", "Personal Care"),
        ("Plintex Care Two", "Personal Care"),
        ("Plintex Care Three", "Personal Care"),
        ("Plintex Care Four", "Personal Care"),
        ("Plintex Care Five", "Personal Care"),
        ("Plintex Care Six", "Personal Care"),
        ("Plintex Care Seven", "Personal Care"),
    ]
    for i, (desc, cat) in enumerate(samples, start=1):
        r = client.post(
            "/api/v1/transactions",
            headers=headers,
            json={"txn_date": f"2026-10-{i:02d}", "description": desc, "amount": 400 + i, "txn_type": "debit", "category": cat},
        )
        assert r.status_code == 201

    db = SessionLocal()
    try:
        engine = CategorizationEngine.for_user(db, user_data["id"], enable_ml=True)
        assert engine.ml_model is not None
        pred_cat, pred_src, pred_conf, _ = engine.categorize("Unknown Vendor", "Zorvax Module Nine", "debit")
        assert pred_cat == "Education"
        assert pred_src == "ml"
        assert pred_conf >= 0.45
    finally:
        db.close()

    # Add an "Other" transaction matching ML pattern, then run /recategorize-auto (single engine load!)
    client.post(
        "/api/v1/transactions",
        headers=headers,
        json={"txn_date": "2026-10-20", "description": "Plintex Care Nine", "amount": 950, "txn_type": "debit", "category": "Other"},
    )
    res = client.post("/api/v1/transactions/recategorize-auto?only_other=true", headers=headers)
    assert res.status_code == 200
    assert res.json()["updated"] >= 1


def test_weekly_yearly_subscriptions_and_irregular_false_positive_rejection(client):
    headers, _ = register_and_get_headers(client, "freq@example.com", "FreqPass123")

    # Weekly recurring SaaS/pass (4 payments, 7 days apart)
    for d in ("2026-10-01", "2026-10-08", "2026-10-15", "2026-10-22"):
        client.post(
            "/api/v1/transactions",
            headers=headers,
            json={"txn_date": d, "description": "WEEKLY CLOUD BACKUP", "merchant": "CloudBackup", "amount": 199.0, "txn_type": "debit"},
        )
    # Yearly recurring membership (2 payments, 365 days apart)
    for d in ("2025-11-10", "2026-11-10"):
        client.post(
            "/api/v1/transactions",
            headers=headers,
            json={"txn_date": d, "description": "ANNUAL DOMAIN RENEWAL", "merchant": "DomainReg", "amount": 1200.0, "txn_type": "debit"},
        )
    # Irregular noisy grocery purchases (must NOT be detected as subscription!)
    for d, amt in (("2026-10-02", 420), ("2026-10-09", 1850), ("2026-10-25", 640)):
        client.post(
            "/api/v1/transactions",
            headers=headers,
            json={"txn_date": d, "description": "UPI/KIRANA MART/GROCERIES", "merchant": "Kirana Mart", "amount": amt, "txn_type": "debit"},
        )

    det = client.post("/api/v1/subscriptions/detect", headers=headers).json()["items"]
    by_merchant = {s["merchant"]: s for s in det}
    assert "CloudBackup" in by_merchant and by_merchant["CloudBackup"]["frequency"] == "weekly"
    assert "DomainReg" in by_merchant and by_merchant["DomainReg"]["frequency"] == "yearly"
    assert "Kirana Mart" not in by_merchant


def test_forecast_handles_missing_months_and_clamps_outliers(client):
    headers, _ = register_and_get_headers(client, "gap@example.com", "GapPass1234")
    # Missing Mar & Apr between Feb and May; sharp spike in May must remain bounded & non-negative
    for dt, amt in (("2026-01-10", 10000), ("2026-02-10", 12000), ("2026-05-10", 18000)):
        client.post(
            "/api/v1/transactions",
            headers=headers,
            json={"txn_date": dt, "description": "EXPENSE", "amount": amt, "txn_type": "debit"},
        )
    pred = client.get("/api/v1/analytics/predictions", headers=headers).json()
    assert pred["target_month"] == "2026-06"
    assert pred["months_analyzed"] == 3
    assert 0 <= pred["predicted_spend"] <= 18000 * 2.5
    assert pred["lower_bound"] <= pred["predicted_spend"] <= pred["upper_bound"]


def test_anomaly_minimum_sample_floor_and_sql_aggregates(client):
    headers, _ = register_and_get_headers(client, "agg@example.com", "AggPass1234")
    for i, (ttype, amt) in enumerate([("credit", 50000), ("debit", 100), ("debit", 250), ("debit", 99000)], start=1):
        client.post(
            "/api/v1/transactions",
            headers=headers,
            json={"txn_date": f"2026-11-0{i}", "description": f"TXN {i}", "amount": amt, "txn_type": ttype},
        )
    # Only 3 debits (< 5 floor) => zero anomalies flagged
    assert client.get("/api/v1/analytics/anomalies", headers=headers).json()["count"] == 0

    lst = client.get("/api/v1/transactions?page=1&page_size=2", headers=headers).json()
    assert lst["total"] == 4
    assert len(lst["items"]) == 2
    assert lst["total_pages"] == 2
    assert lst["total_debits"] == 99350.0
    assert lst["total_credits"] == 50000.0


def test_gemini_merchant_digit_redaction(client):
    assert _redact_numeric_ids("UPI Phone 9876543210 Store") == "UPI Phone [REDACTED] Store"

    headers, user_data = register_and_get_headers(client, "redact@example.com", "RedPass123")
    client.post(
        "/api/v1/transactions",
        headers=headers,
        json={"txn_date": "2026-11-05", "description": "Transfer 9876543210", "merchant": "Person 9876543210", "amount": 1500, "txn_type": "debit"},
    )
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_data["id"]).first()
        ctx = build_sanitized_financial_context(db, user)
        assert "9876543210" not in str(ctx)
        assert "[REDACTED]" in str(ctx)
    finally:
        db.close()
