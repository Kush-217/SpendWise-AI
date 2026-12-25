# SpendWise AI — Initial Audit (`PHASE 1`)

**Date:** 2026-12-26  
**Scope:** Full read-through of `frontend/`, `backend/`, `tests/`, `docs/`, `.gitignore`, `.env.example`, and runtime tooling **before** applying Phase 2–9 fixes from this audit pass.

## Feature Classification Matrix

| Feature / Area | Classification | Actual Evidence at Start of Audit |
|---|---|---|
| Registration, Login, Profile, Settings, Password Change | **1. Working and verified** | Covered by `test_auth_and_isolation.py` + live browser QA. |
| User Data Isolation | **1. Working and verified** | Tested across transactions, subscriptions, goals, budgets, rules, imports, dashboard, and reports. |
| Transaction CRUD & Bulk Categorize | **1. Working and verified** | Works end-to-end; **optimization bug found**: `list_transactions` loads all matching rows into RAM via `q.all()` for totals, and `auto_recategorize_uncategorized` retrains ML + reloads rules inside a per-row loop (N+1). |
| Bank CSV Import (HDFC/ICICI/SBI/Axis/Kotak/Generic) | **3. Partially working** | Single-request flow works on synthetic inline strings (26 pytest tests passing), **gap found**: no standalone fixture files in `tests/fixtures/csv/`, and no concurrency lock / atomic status transition preventing double-import under concurrent `/confirm` calls. |
| CSV/PDF Reports & Exports | **1. Working and verified** | All 5 report types preview, CSV formula-safe export (incl. leading whitespace), and XML-escaped ReportLab PDF export verified via pytest & live browser QA. |
| Subscription Detection & Management | **2. Implemented but not verified** (partial) | Monthly detection + non-destructive confirm/cancel verified; weekly, quarterly, yearly, and false-positive rejection tests are missing. |
| Spending Forecasts (Ridge + EWMA) | **3. Partially working** | Works on consecutive monthly demo data; **edge-case bug found**: `x = np.arange(n)` compresses missing months (e.g., Jan, Feb, May treated as consecutive), and no upper clamp guards against runaway slope on noisy 3-month spikes. |
| Anomaly Detection (MAD + Isolation Forest) | **2. Implemented but not verified** (partial) | Verified on Demo Mode + dismiss persistence; missing explicit tests for `<5` sample floor and `Rent`/`Investments` false-positive suppression. |
| Auto Categorization (Rules + Keywords + TF-IDF/MNB) | **3. Partially working** | User rules + Indian merchant keywords verified; **gap**: TF-IDF + MultinomialNB fallback (`>=12` corrections across `>=2` categories) had zero automated tests proving it trains and predicts properly. |
| Google Gemini API Integration | **2. Implemented but not verified** | Updated to `gemini-3.5-flash-lite` with mocked unit tests & error classifier; live Gemini call is **blocked** (`GEMINI_API_KEY` unset). Additional privacy minimization (masking 6+ digit numeric runs in merchant names sent externally) recommended. |
| Local AI Fallback | **1. Working and verified** | DB-grounded deterministic answers verified via pytest and live browser QA. |
| Frontend UI (14 pages, Light/Dark modes) | **1. Working and verified** (manual QA) | Built cleanly (`tsc -b && vite build`) and walked in browser; **gap**: zero automated frontend unit/component tests (Vitest/RTL) exist yet. |
| Frontend API Client (`api.ts`) | **3. Partially working** | Handles JWT/401 cleanly; **minor gaps**: does not sanitize `Content-Disposition` filename or check JSON `Content-Type` before `res.json()`, and `localStorage` JWT XSS tradeoff needs explicit documentation. |
| Database Migrations (Alembic) | **1. Working and verified** | `0001_initial_schema` applies cleanly (`alembic current` at head) and matches SQLAlchemy models. |
| Rate Limiting & Production Secrets | **1. Working and verified** | In-memory limiter prunes stale keys (`>4096`), `TRUST_PROXY_HEADERS=false` default, strong `SECRET_KEY` required when `APP_ENV=production`. |
| Backend Test Coverage (`pytest-cov`) | **5. Missing** | `pytest-cov` is not installed yet; line-by-line coverage percentage is unmeasured. |
| Automated Frontend Tests | **5. Missing** | No `vitest` / Testing Library suite configured in `frontend/package.json`. |
| GitHub Actions CI Workflow | **5. Missing** | No `.github/workflows/ci.yml` present yet. |
| Standalone Synthetic Bank CSV Fixtures | **5. Missing** | No `tests/fixtures/csv/` directory exists yet. |
| Password Reset ("Forgot Password") Flow | **5. Missing** | Not implemented (only authenticated `change-password` exists); requires outbound email service/token flow if added later. |
