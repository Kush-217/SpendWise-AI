# SpendWise AI — Testing Report

**Date:** 2026-12-26  
**Runtime:** Windows, Python 3.15.1 (`backend/.venv`), pytest 9.2.0, Node v25.9.0, Vite 6.4.6

## Backend Pytest Summary

Command executed:

```powershell
.\backend\.venv\Scripts\python.exe -m pytest tests -v
```

| Metric | Value |
|---|---|
| Total Tests | **26** |
| Passed | **26** |
| Failed | **0** |
| Skipped | **0** |
| Warnings | **0** |
| Duration | `20.36s` |

### Coverage by Module

| Test File | Count | Scope |
|---|---|---|
| `tests/test_auth_and_isolation.py` | 4 | Registration, duplicate email 409, login, password change, weak password 422, unauth 401, cross-user isolation (transactions, subscriptions, goals, dashboard) |
| `tests/test_csv_import.py` | 3 | Currency (`₹`, `Rs.`, parentheses, `Cr`/`Dr`) & date parsing, HDFC preamble/dedupe/cancel, manual column remap (signed amount) |
| `tests/test_indian_banks_csv.py` | 7 | Synthetic HDFC, ICICI, SBI, Axis, Kotak, generic Latin-1 `;` + `D`/`C`, binary/extension upload rejection |
| `tests/test_categorization.py` | 1 | Keyword categorization across Indian merchants + rule learning from manual corrections |
| `tests/test_subscriptions.py` | 1 | Recurring monthly detection, confidence score, non-destructive confirm/cancel across re-scans |
| `tests/test_analytics_and_ml.py` | 1 | Sparse-data fallback, Ridge+EWMA forecast bounds, anomaly detection & persistent dismissal, Demo Mode load/clear |
| `tests/test_budgets_savings_reports.py` | 1 | Budget alert exceeded calculation, savings goal contribution/completion, all 5 report previews, formula-safe CSV, PDF bytes |
| `tests/test_assistant.py` | 1 | Local analytics DB-grounded replies, history persistence, clear history, AI opt-out toggle |
| `tests/test_security_and_gemini.py` | 7 | Prod `SECRET_KEY` check, expired/tampered JWT, security headers, rate limiter, cross-user budgets/imports/rules/reports + pending file cleanup, PDF XML escaping & whitespace CSV injection, Gemini error classification/mocked `gemini-3.5-flash-lite` config/PII-free context |

## Remaining Test Gaps / Issues

- **Live Gemini API call**: Not executed against Google's servers because `GEMINI_API_KEY` is intentionally unset in this environment; mocked unit tests verify the `google-genai` 3.12.0 call signature, `gemini-3.5-flash-lite` parameter handling, error classification, and safe fallback.
- **No automated frontend unit/E2E runner (Vitest/Playwright)** is installed in `frontend/` yet; frontend verification relied on `tsc -b && vite build` plus interactive browser QA across all 14 pages.
- **No PostgreSQL integration CI run**: Schema compatibility is maintained via SQLAlchemy ORM and Alembic `render_as_batch`, tested against SQLite.
