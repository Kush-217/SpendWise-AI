# SpendWise AI — System Architecture

## Overview

SpendWise AI follows a clean layered full-stack architecture designed for single-user simplicity in local development and strict multi-tenant user isolation for production deployments.

```text
React + TypeScript + Vite (Tailwind CSS v4, Recharts, Lucide)
        │  REST/JSON + JWT Bearer Token + Multipart CSV Upload
        ▼
FastAPI Backend (CORS, Security Headers, Sliding-Window Rate Limiter)
        ├── Routers: auth, transactions, imports, subscriptions,
        │            analytics, budgets, assistant, reports
        ├── Services:
        │     ├── csv_parser.py            (Multi-bank Indian CSV engine)
        │     ├── categorizer.py           (User rules -> Keywords -> ML)
        │     ├── subscription_detector.py (Fuzzy merchant + interval stats)
        │     ├── analytics_engine.py      (Pandas/NumPy real-time metrics)
        │     ├── ml_engine.py             (Ridge+EWMA & IsolationForest+MAD)
        │     ├── gemini_service.py        (Privacy-safe Gemini + local fallback)
        │     ├── report_service.py        (Formula-safe CSV & ReportLab PDF)
        │     └── seed_service.py          (Explicit Demo Mode generator)
        └── Data Layer: SQLAlchemy 2.x ORM + Alembic migrations
              ├── Dev:  SQLite (WAL mode, FK enforcement)
              └── Prod: PostgreSQL (psycopg)
```

## Database Schema (9 Core Models)

Every financial table includes a `user_id` foreign key with `ON DELETE CASCADE` and composite indexes scoped by `user_id` to guarantee zero cross-user leakage:

1. `users` — account credentials (SHA-256 + bcrypt), currency, theme, AI opt-in, alert threshold, demo flag
2. `categories` — 14 seeded categories per user with color & icon metadata
3. `transactions` — immutable `raw_description`, cleaned description, extracted merchant, amount magnitude, `txn_type` (`debit`/`credit`), category provenance/confidence, recurring flag, anomaly flags/reason/dismissal, `is_demo`, deterministic SHA-256 `fingerprint`
4. `category_rules` — manual and learned merchant-to-category rules prioritized above default keywords
5. `subscriptions` — `origin` (`detected` vs `manual`), `is_confirmed`, billing frequency, interval confidence, last/next dates, annual cost, `status` (`active`/`paused`/`cancelled`)
6. `budgets` — monthly `TOTAL` and per-category caps with customizable alert thresholds
7. `savings_goals` — targets, accumulated amounts, monthly targets, target dates, completion status
8. `import_history` — batch audit log with file hash, detected bank format, column mappings, duplicate/error counts
9. `ai_conversation_history` — per-user persisted assistant transcript tagged with `provider` (`gemini` vs `local`)

## Security Architecture

- **Passwords**: SHA-256 pre-hash + `bcrypt` (cost 12) preventing bcrypt's 72-byte truncation bug.
- **Auth**: HS256 JWT tokens with configurable expiry; `SECRET_KEY` read strictly from environment (random ephemeral secret in dev if unset).
- **Data Isolation**: Every query filters strictly by `current_user.id`. Cross-user mutations return `404`.
- **Untrusted CSV Handling**: Size limit (`MAX_UPLOAD_MB`), row cap (`MAX_CSV_ROWS`), extension validation, UUID-validated pending file storage preventing path traversal, temporary CSV cleanup on confirm/cancel.
- **CSV Export Safety**: Formula injection mitigation (`'`), neutralizing cells starting with `=`, `+`, `-`, `@`, `\t`, `\r`.
- **AI Privacy & Gemini Compatibility**: Default model is `gemini-3.5-flash-lite` (updated from deprecated `gemini-2.5-flash`). `gemini_service.py` omits unsupported sampling parameters for Flash-Lite, ends prompts with the user turn, validates/bounds responses (stripping control chars and masking echoed API keys), classifies errors cleanly (invalid key, 429 quota, 404 model, network timeout), and sends aggregated metrics plus up to 20 active subscriptions, 8 largest debits (date, category, amount, redacted merchant name), and up to 6 redacted chat snippets (emails/UPI IDs, PAN-like tokens, and 6+ digit runs masked; raw narrations, reference IDs, notes, emails, names, phones, and credentials omitted). API keys stay server-side only.
- **HTTP & File Hardening**: `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, API `Content-Security-Policy`, production `Strict-Transport-Security`, strict CORS allowlist, sliding-window rate limiting with stale-bucket pruning, proxy-header trust gating (`TRUST_PROXY_HEADERS`), binary/null-byte upload rejection, 24h stale pending CSV cleanup, ReportLab XML escaping, and whitespace-aware CSV formula neutralization.
