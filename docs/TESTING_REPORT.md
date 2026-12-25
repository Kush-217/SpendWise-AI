# SpendWise AI — Testing Report

**Date:** 2026-12-26  
**Runtime:** Windows, Python 3.15.1 (`backend/.venv`), pytest 9.2.0, pytest-cov 7.1.0, Node v22.24.0 LTS (`npm 10.9.9`), Vitest 5.1.2, Vite 6.4.6

## Backend Pytest Summary

Command executed:

```powershell
.\backend\.venv\Scripts\python.exe -m pytest -v --cov=app --cov-report=term-missing
```

| Metric | Value |
|---|---|
| Total Backend Tests | **34** |
| Passed | **34** |
| Failed | **0** |
| Skipped | **0** |
| Warnings | **0** |
| Line Coverage (`backend/app`) | **90%** (`2,461 / 2,739` statements) |
| Duration | `86.14s` |

### Coverage by Module

| Module | Stmts | Miss | Cover |
|---|---:|---:|---:|
| `backend/app/models.py` | 174 | 0 | 100% |
| `backend/app/database.py` | 30 | 0 | 100% |
| `backend/app/constants.py` | 9 | 0 | 100% |
| `backend/app/routers/assistant.py` | 38 | 0 | 100% |
| `backend/app/routers/reports.py` | 27 | 0 | 100% |
| `backend/app/schemas.py` | 295 | 1 | 99% |
| `backend/app/services/seed_service.py` | 67 | 1 | 99% |
| `backend/app/routers/analytics.py` | 40 | 1 | 98% |
| `backend/app/main.py` | 69 | 4 | 94% |
| `backend/app/services/analytics_engine.py` | 187 | 12 | 94% |
| `backend/app/config.py` | 74 | 6 | 92% |
| `backend/app/services/categorizer.py` | 114 | 8 | 93% |
| `backend/app/services/csv_parser.py` | 318 | 25 | 92% |
| `backend/app/services/ml_engine.py` | 144 | 13 | 91% |
| `backend/app/services/subscription_detector.py` | 130 | 14 | 89% |
| `backend/app/security.py` | 85 | 11 | 87% |
| `backend/app/routers/auth.py` | 104 | 4 | 96% |
| `backend/app/routers/imports.py` | 202 | 29 | 86% |
| `backend/app/services/report_service.py` | 172 | 31 | 82% |
| `backend/app/routers/transactions.py` | 168 | 49 | 71% |
| `backend/app/routers/budgets.py` | 96 | 23 | 76% |
| `backend/app/services/gemini_service.py` | 137 | 41 | 70% |

### Backend Test Files

| Test File | Count | Scope |
|---|---|---|
| `tests/test_auth_and_isolation.py` | 4 | Registration, duplicate email 409, login, password change, weak password 422, unauth 401, cross-user isolation |
| `tests/test_csv_import.py` | 3 | Currency (`₹`, `Rs.`, parentheses, `Cr`/`Dr`) & date parsing, HDFC preamble/dedupe/cancel, manual column remap |
| `tests/test_indian_banks_csv.py` | 7 | Synthetic HDFC, ICICI, SBI, Axis, Kotak, generic Latin-1 `;` + `D`/`C`, binary/extension upload rejection |
| `tests/test_ml_and_fixtures.py` | 7 | Disk fixtures in `tests/fixtures/csv/`, concurrent confirm race (200 + 409), TF-IDF + MultinomialNB fallback + single-engine recategorize, weekly/yearly subs & irregular rejection, missing-month Ridge forecast clamping, anomaly `<5` floor & SQL aggregates, Gemini digit redaction |
| `tests/test_categorization.py` | 1 | Keyword categorization across Indian merchants + rule learning from manual corrections |
| `tests/test_subscriptions.py` | 1 | Recurring monthly detection, confidence score, non-destructive confirm/cancel across re-scans |
| `tests/test_analytics_and_ml.py` | 1 | Sparse-data fallback, Ridge+EWMA forecast bounds, anomaly detection & persistent dismissal, Demo Mode load/clear |
| `tests/test_budgets_savings_reports.py` | 1 | Budget alert exceeded calculation, savings goal contribution/completion, all 5 report previews, formula-safe CSV, PDF bytes |
| `tests/test_assistant.py` | 1 | Local analytics DB-grounded replies, history persistence, clear history, AI opt-out toggle |
| `tests/test_security_and_gemini.py` | 8 | Prod `SECRET_KEY` check, expired/tampered JWT, security headers, rate limiter, cross-user budgets/imports/rules/reports + pending file cleanup, PDF XML escaping & whitespace CSV injection, Gemini error classification/mocked `gemini-3.5-flash-lite` config/PII-free context, AI response validation (`_validate_ai_response`), isolated `data/reset` pending cleanup, budget invalid-month `422` & CRUD |

## Frontend Checks (`npm ci`, `npm test`, `npm run build` on Node v22.24.0 LTS)

Commands executed inside `frontend/` with Node `v22.24.0` LTS (`npm 10.9.9`, **zero `EBADENGINE` warnings**):

| Check | Status | Result |
|---|---|---|
| `npm ci` | **PASSED** | `added 200 packages, audited 207 packages`, `0 vulnerabilities` |
| `npm test` (`vitest run`) | **PASSED** | `Test Files 2 passed (2)`, `Tests 17 passed (17)` (11 in `api.test.ts`, 6 in `app.test.tsx`) |
| `npm run build` (`tsc -b && vite build`) | **PASSED** | `0` TypeScript errors, route-level code splitting active (`index` main chunk `218.53 kB` / `70.47 kB` gzip; Recharts lazy-loaded `409.48 kB`) |

Covers currency/percent/date formatters, Landing Page + theme toggle, `ProtectedRoute` redirect to `/login`, Register client-side password/mismatch validation, Login HTTP 401 server error display, lazy-loaded route rendering under `<Suspense>`, non-JSON HTML & malformed JSON API rejection, FastAPI error formatting, HTTP 401 token clearing, and `Content-Disposition` filename safety (RFC 5987 UTF-8, POSIX/Windows traversal, escaped quotes, control chars, dot-only, reserved Windows names, missing/malformed headers).

## Database Migration Check (Isolated Temp Test DB)

Verified `alembic current` → `alembic upgrade head` → `alembic current` against a temporary SQLite database: upgraded cleanly to `0001_initial_schema (head)` (all exit codes `0`). Existing local DB (`backend/data/spendwise.db`) SHA-256 matched before and after (`INTACT=True`).

## Remaining Gaps / Blocked Checks

- **Live Gemini API call**: **BLOCKED** — `GEMINI_API_KEY` is unset in this environment; mocked unit tests verify the `google-genai` 3.12.0 call path, `gemini-3.5-flash-lite` parameter handling, error classification, email/UPI/PAN/digit redaction, budget-notes omission, and safe fallback.
- **PostgreSQL integration run**: **NOT RUN** — tested against SQLite; schema uses SQLAlchemy ORM and Alembic `render_as_batch`.
- **Recharts deprecation notice (non-blocking)**: `recharts@2.15.4` logs a deprecation warning recommending v3. (Zero Node `EBADENGINE` warnings under Node `v22.24.0` LTS; CI pins Node `22` and `frontend/.nvmrc` is set to `22`.)
