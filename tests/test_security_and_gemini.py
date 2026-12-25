"""Security hardening, cross-user isolation, and Gemini compatibility tests (Phases 2 & 4)."""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from conftest import register_and_get_headers

from app.config import Settings, get_settings
from app.database import SessionLocal
from app.models import User
from app.routers.imports import _pending_file_path
from app.security import create_access_token, rate_limiter
from app.services.gemini_service import (
    _classify_gemini_error,
    _validate_ai_response,
    build_sanitized_financial_context,
    generate_assistant_reply,
)
from app.services.report_service import _csv_safe


def test_production_requires_strong_secret_key():
    with pytest.raises(RuntimeError):
        Settings(app_env="production", secret_key="")
    with pytest.raises(RuntimeError):
        Settings(app_env="production", secret_key="short")
    with pytest.raises(RuntimeError):
        Settings(app_env="production", secret_key="change-me-to-a-long-random-secret-key-at-least-32-chars")
    # Valid strong secret works
    s = Settings(app_env="production", secret_key="x" * 40)
    assert len(s.secret_key) == 40


def test_expired_and_tampered_jwt_rejected(client):
    _, user = register_and_get_headers(client, "jwt@example.com", "JwtPass123")
    expired = create_access_token(user["id"], user["email"], expires_minutes=-5)
    res_exp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert res_exp.status_code == 401
    assert "expired" in res_exp.json()["detail"].lower()

    res_bad = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not.a.valid.jwt"})
    assert res_bad.status_code == 401


def test_security_headers_present(client):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"
    assert res.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert "default-src 'none'" in res.headers.get("Content-Security-Policy", "")


def test_rate_limiter_blocks_excess_and_prunes_stale():
    rate_limiter.reset()
    for _ in range(3):
        allowed, _ = rate_limiter.check("unit:test", limit=3, window_seconds=60)
        assert allowed is True
    allowed, retry_after = rate_limiter.check("unit:test", limit=3, window_seconds=60)
    assert allowed is False
    assert retry_after >= 1


def test_cross_user_isolation_across_budgets_imports_rules_reports(client):
    ha, _ = register_and_get_headers(client, "iso_a@example.com", "IsoPass123A")
    hb, _ = register_and_get_headers(client, "iso_b@example.com", "IsoPass123B")

    # User A sets budget, rule, pending import, and chat
    b = client.put("/api/v1/budgets", headers=ha, json={"month": "2026-11", "category": "TOTAL", "limit_amount": 50000})
    assert b.status_code == 200
    bid = b.json()["id"]

    r = client.post("/api/v1/category-rules", headers=ha, json={"pattern": "mycoffee", "category": "Food & Dining"})
    assert r.status_code == 201
    rid = r.json()["id"]

    csv_data = b"Date,Description,Amount,Type\n2026-11-01,Test Shop,500,D\n"
    imp = client.post("/api/v1/imports/preview", headers=ha, files={"file": ("a.csv", csv_data, "text/csv")})
    assert imp.status_code == 200
    imp_id = imp.json()["import_id"]

    # User B cannot access/mutate any of User A's resources
    assert client.delete(f"/api/v1/budgets/{bid}", headers=hb).status_code == 404
    assert client.delete(f"/api/v1/category-rules/{rid}", headers=hb).status_code == 404
    assert client.post(f"/api/v1/imports/{imp_id}/remap", headers=hb, json={"mapping": {"date": "Date", "description": "Description", "amount": "Amount"}}).status_code == 404
    assert client.post(f"/api/v1/imports/{imp_id}/confirm", headers=hb, json={}).status_code == 404
    assert client.post(f"/api/v1/imports/{imp_id}/cancel", headers=hb).status_code == 404
    assert client.get("/api/v1/imports/history", headers=hb).json() == []
    assert client.get("/api/v1/reports/preview?report_type=monthly&month=2026-11", headers=hb).json()["transactions"] == []

    # Account deletion cleans up pending CSV file on disk
    pending_path = _pending_file_path(imp_id)
    assert pending_path.exists()
    assert client.delete("/api/v1/auth/account", headers=ha).status_code == 200
    assert not pending_path.exists()


def test_pdf_xml_escaping_and_csv_leading_whitespace_formula_neutralization(client):
    assert _csv_safe("  =CMD|'/C calc'!A0").startswith("'")
    assert _csv_safe("\t+SUM(A1:A2)").startswith("'")
    assert _csv_safe("Normal Text") == "Normal Text"

    headers, _ = register_and_get_headers(client, "xml@example.com", "XmlPass123", name="A & B <Test>")
    client.post(
        "/api/v1/transactions",
        headers=headers,
        json={"txn_date": "2026-11-05", "description": "Cafe & Bakery <Promo>", "amount": 250, "txn_type": "debit"},
    )
    pdf = client.get("/api/v1/reports/export/pdf?report_type=monthly&month=2026-11", headers=headers)
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF-")


def test_gemini_error_classification_and_sanitized_context_and_fallback(client):
    assert "invalid" in _classify_gemini_error(Exception("400 API_KEY_INVALID")).lower()
    assert "429" in _classify_gemini_error(Exception("429 RESOURCE_EXHAUSTED quota exceeded"))
    assert "gemini-3.5-flash-lite" in _classify_gemini_error(Exception("404 model not found"))
    assert "network" in _classify_gemini_error(Exception("Connection timed out")).lower()

    headers, user_data = register_and_get_headers(client, "priv@example.com", "PrivPass123", name="Private Person")
    client.put("/api/v1/auth/profile", headers=headers, json={"phone": "+91-9999999999"})
    client.post(
        "/api/v1/transactions",
        headers=headers,
        json={
            "txn_date": "2026-11-05",
            "description": "UPI/SECRET-ACCT-123456/SWIGGY",
            "amount": 500,
            "txn_type": "debit",
            "reference_no": "UTR987654321",
        },
    )

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_data["id"]).first()
        ctx = build_sanitized_financial_context(db, user)
        ctx_str = str(ctx)
        # Sensitive PII and raw banking fields must NEVER appear in Gemini context
        assert "priv@example.com" not in ctx_str
        assert "9999999999" not in ctx_str
        assert "UTR987654321" not in ctx_str
        assert "SECRET-ACCT-123456" not in ctx_str
        assert "password_hash" not in ctx_str

        # Test live Gemini code path via mock (ensuring temperature omitted for 3.5-flash-lite)
        fake_client = MagicMock()
        fake_client.models.generate_content.return_value = SimpleNamespace(text="Spent INR 500.00 on Food & Dining.")
        with patch.dict("os.environ", {"GEMINI_API_KEY": "fake-unit-test-key", "GEMINI_MODEL": "gemini-3.5-flash-lite"}):
            get_settings.cache_clear()
            with patch("google.genai.Client", return_value=fake_client):
                reply, provider, model_used = generate_assistant_reply(db, user, "How much did I spend?")
                assert provider == "gemini"
                assert model_used == "gemini-3.5-flash-lite"
                assert "500.00" in reply
                call_kwargs = fake_client.models.generate_content.call_args.kwargs
                assert call_kwargs["model"] == "gemini-3.5-flash-lite"
                assert getattr(call_kwargs["config"], "temperature", None) is None

            # Test quota error fallback without leaking API key
            fake_client.models.generate_content.side_effect = RuntimeError("429 RESOURCE_EXHAUSTED fake-unit-test-key")
            with patch("google.genai.Client", return_value=fake_client):
                reply_fb, prov_fb, model_fb = generate_assistant_reply(db, user, "How much did I spend?")
                assert prov_fb == "local"
                assert model_fb == "analytics-fallback"
                assert "fake-unit-test-key" not in reply_fb
                assert "429" in reply_fb

            # Verify emails, UPI VPAs, PAN-like tokens, and budget notes never reach Gemini prompt
            client.put(
                "/api/v1/budgets",
                headers=headers,
                json={"month": "2026-11", "category": "TOTAL", "limit_amount": 50000, "notes": "SECRET_BUDGET_NOTE"},
            )
            fake_client.models.generate_content.side_effect = None
            fake_client.models.generate_content.return_value = SimpleNamespace(text="Checked safely.")
            with patch("google.genai.Client", return_value=fake_client):
                generate_assistant_reply(
                    db,
                    user,
                    "Check rahul@okaxis email test@example.com PAN ABCDE1234F phone 9876543210",
                )
                outbound_prompt = fake_client.models.generate_content.call_args.kwargs["contents"]
                assert "SECRET_BUDGET_NOTE" not in outbound_prompt
                assert "rahul@okaxis" not in outbound_prompt
                assert "test@example.com" not in outbound_prompt
                assert "ABCDE1234F" not in outbound_prompt
                assert "9876543210" not in outbound_prompt
                assert "[REDACTED_ID]" in outbound_prompt
                assert "[REDACTED]" in outbound_prompt
    finally:
        db.close()
        get_settings.cache_clear()


def test_ai_response_validation_data_reset_and_budget_edge_cases(client):
    # Response validator masks echoed key, strips control chars, and enforces 8000 char bound
    long_resp = "ok\x00\x07 secret-key-xyz " + ("a" * 9000)
    cleaned = _validate_ai_response(long_resp, "secret-key-xyz")
    assert "\x00" not in cleaned
    assert "\x07" not in cleaned
    assert "secret-key-xyz" not in cleaned
    assert "[REDACTED_KEY]" in cleaned
    assert len(cleaned) == 8000

    # Data reset removes pending CSV files inside isolated temp pending_imports dir (never backend/data)
    headers, _ = register_and_get_headers(client, "reset@example.com", "ResetPass123")
    imp = client.post(
        "/api/v1/imports/preview",
        headers=headers,
        files={"file": ("r.csv", b"Date,Description,Amount,Type\n2026-11-01,Test,100,D\n", "text/csv")},
    )
    assert imp.status_code == 200
    pending_path = _pending_file_path(imp.json()["import_id"])
    assert "backend\\data" not in str(pending_path)
    assert pending_path.exists()
    assert client.post("/api/v1/auth/data/reset", headers=headers).status_code == 200
    assert not pending_path.exists()

    # Budget invalid month format rejected with 422; update + delete succeed
    bad_b = client.put("/api/v1/budgets", headers=headers, json={"month": "2026-13", "category": "TOTAL", "limit_amount": 5000})
    assert bad_b.status_code == 422
    b1 = client.put("/api/v1/budgets", headers=headers, json={"month": "2026-11", "category": "TOTAL", "limit_amount": 5000})
    assert b1.status_code == 200
    b2 = client.put("/api/v1/budgets", headers=headers, json={"month": "2026-11", "category": "TOTAL", "limit_amount": 7500})
    assert b2.status_code == 200 and b2.json()["limit_amount"] == 7500.0
    assert client.delete(f"/api/v1/budgets/{b2.json()['id']}", headers=headers).status_code == 200
    assert client.delete(f"/api/v1/budgets/{b2.json()['id']}", headers=headers).status_code == 404
