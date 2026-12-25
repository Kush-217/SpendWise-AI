# SpendWise AI — Security Audit Report

**Audit Date:** 2026-12-26  
**Scope:** Backend (`backend/app/`), database/migrations (`backend/alembic/`), frontend (`frontend/src/`), environment config (`.env.example`), and deployment instructions (`docs/DEPLOYMENT.md`).

> This is an internal engineering code audit with automated security regression tests — **not** an external penetration test or formal compliance certification (e.g., SOC 2 / PCI-DSS).

## Findings & Fixes Applied

| ID | Severity | Area | Finding | Fix Applied | Verification |
|---|---|---|---|---|---|
| SEC-01 | **High** | Deployment / JWT | In `production` (`APP_ENV=production`), missing or placeholder `SECRET_KEY` silently fell back to a per-process random key (breaking sessions on restart/multi-worker). | `Settings.model_post_init` now raises `RuntimeError` if `APP_ENV=production` and `SECRET_KEY` is empty, contains `change-me`, or is `< 32` chars. | `test_production_requires_strong_secret_key` PASS |
| SEC-02 | **High** | PDF Export | User-supplied `full_name` and report titles passed raw into ReportLab `Paragraph(...)`, allowing XML markup errors or injection (e.g. `A & B <script>`). | Escaped dynamic strings with `xml.sax.saxutils.escape`. | `test_pdf_xml_escaping_and_csv_leading_whitespace_formula_neutralization` PASS |
| SEC-03 | **High** | File Upload | Binary files renamed to `.csv` (e.g., `MZ...` containing `\x00`) could fall back to Latin-1 decoding and be stored as pending CSV files. | `decode_csv_bytes` now rejects null bytes (`\x00` in first 8 KB) and payloads with `>5%` non-printable control chars. | `test_malicious_binary_and_extension_uploads_rejected` PASS |
| SEC-04 | **Medium** | Disk Hygiene / Privacy | Abandoned pending CSV uploads stayed on disk indefinitely, including after `POST /auth/data/reset` or `DELETE /auth/account`. | Added 24-hour stale file sweep on upload plus explicit deletion of user pending CSVs during reset and account deletion. | `test_cross_user_isolation_across_budgets_imports_rules_reports` PASS |
| SEC-05 | **Medium** | CSV Export | `_csv_safe` checked only `text[0]`, allowing leading-whitespace bypass (`"  =CMD\|..."`) for spreadsheet formula injection. | Checks both `text[0]` and `text.lstrip(" \t\r\n")[0]`. | `test_pdf_xml_escaping_and_csv_leading_whitespace_formula_neutralization` PASS |
| SEC-06 | **Medium** | Rate Limiting / DoS | `SlidingWindowRateLimiter._buckets` grew unbounded over time with unique client IPs, and `get_client_ip` blindly trusted `X-Forwarded-For`. | Added stale-bucket pruning when `>4096` keys exist, and gated `X-Forwarded-For` behind `TRUST_PROXY_HEADERS=false` default. | `test_rate_limiter_blocks_excess_and_prunes_stale` PASS |
| SEC-07 | **Low** | HTTP Headers | API responses lacked `Content-Security-Policy` and production `Strict-Transport-Security`. | Added `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'` on API routes (preserving dev `/api/docs`) and HSTS when `APP_ENV=production`. | `test_security_headers_present` PASS |
| SEC-08 | **Low** | Gemini AI Privacy | Verbose error exceptions or long chat turns risk accidental exposure if mishandled. | Added `_classify_gemini_error` returning sanitized user-safe diagnostics, capped history snippet to 300 chars, verified zero PII/reference IDs/keys in context or fallback replies. | `test_gemini_error_classification_and_sanitized_context_and_fallback` PASS |

## Controls Verified Across Audit Categories

- **A. Authentication**: SHA-256 pre-hash + `bcrypt` (cost 12), HS256 JWT with `exp`, `iat`, `type=access`, active-user DB check; expired/tampered/missing tokens return `401`.
- **B. User Isolation**: Verified cross-user denial (`404` or empty own-only set) across transactions, subscriptions, savings goals, budgets, category rules, imports (preview/remap/confirm/cancel/history), analytics dashboard, and reports.
- **C. File Security**: Extension allowlist (`.csv`/`.txt`), `MAX_UPLOAD_MB=10`, `MAX_CSV_ROWS=25000`, UUID-validated paths blocking traversal, binary/null-byte rejection, temp file cleanup.
- **D. API Security**: Explicit CORS origin allowlist (no wildcard `*` with credentials), per-IP sliding-window rate limits (`auth`, `upload`, `api`), Pydantic v2 validation, generic `500` error handler suppressing tracebacks.
- **E. Database Security**: Parameterized SQLAlchemy ORM queries throughout (zero string-interpolated raw SQL), SQLite `PRAGMA foreign_keys=ON` and WAL mode, Alembic migrations for controlled schema evolution.
- **F. Deployment Security**: `.env` excluded in `.gitignore`, zero committed secrets, `VITE_*` contains only public API base URL (never `GEMINI_API_KEY` or `SECRET_KEY`), HTTPS/PostgreSQL documented in `docs/DEPLOYMENT.md`.

## Remaining Recommendations for Production Scale

- **Distributed rate limiting**: Move in-memory rate limiter to Redis when running multiple backend workers/replicas.
- **JWT storage**: Tokens are stored in `localStorage` in the SPA for dev simplicity; consider `HttpOnly; Secure; SameSite=Strict` cookies + CSRF protection for high-sensitivity internet-facing deployments.
- **Re-authentication on destructive ops**: Prompt for current password confirmation before `DELETE /auth/account` and `POST /auth/data/reset`.
- **Database backups**: Automate encrypted daily PostgreSQL snapshots (`pg_dump` or managed PITR) and periodically test restores.
