# SpendWise AI

An AI-powered personal finance, bank statement CSV import, subscription detection, and financial analytics SaaS platform built with **FastAPI**, **SQLAlchemy**, **Pandas/NumPy/Scikit-learn**, **Google Gemini**, and **React + TypeScript + Tailwind CSS**.

## Key Features

- **14 Complete Pages**: Landing, Register, Login, Dashboard, Transactions, Bank CSV Import, Subscription Manager, Expense Analytics & ML, Budget Planner, Savings Tracker, AI Financial Assistant, Financial Reports, User Settings, and Profile Management.
- **Robust Indian Bank CSV Import**: Auto-detects preamble metadata rows and columns across HDFC, ICICI, SBI, Axis, Kotak, and custom CSV formats; supports manual remapping, INR/lakh formatting, multiple date formats, debit/credit or signed amount columns, SHA-256 duplicate prevention, and transparent error reporting.
- **Automatic Categorization**: 14 categories combining custom/learned user rules, curated Indian & global merchant keywords, and optional per-user TF-IDF + MultinomialNB classification.
- **Smart Subscription Detection**: Fuzzy merchant clustering + interval analysis (weekly/monthly/quarterly/yearly) with confidence scores, upcoming payment windows, and clear distinction between auto-detected and confirmed items (never auto-cancels real subscriptions).
- **Data Science & ML**: Ridge Regression + EWMA spending forecasts with uncertainty bands (with graceful fallbacks when history is limited), plus Modified Z-Score & Isolation Forest anomaly detection with dismissible explanations.
- **AI Financial Assistant**: Optional Google Gemini integration (`gemini-3.5-flash-lite`) paired with a deterministic local analytics engine whenever `GEMINI_API_KEY` is unconfigured or unavailable. When Gemini is enabled, the backend sends aggregated monthly/category/budget/forecast metrics plus up to 20 active subscriptions, 8 largest debits (date, category, amount, and redacted merchant name), and up to 6 recent chat snippets with emails/UPI IDs, PAN-like tokens, and 6+ digit numeric runs masked — never emails, names, phone numbers, raw bank narrations, reference IDs, budget notes, or credentials.
- **Financial Reports**: Monthly, annual, category-wise, subscription, and income-vs-expense previews with formula-safe CSV and branded PDF exports.
- **Security**: Bcrypt hashing (SHA-256 pre-hash), HS256 JWT authentication, strict per-user data isolation, rate limiting, security headers, and upload hardening.

## Project Structure

```text
SpendWise-AI/
├── .github/       # GitHub Actions CI workflow (backend tests/migrations + frontend tests/build)
├── backend/       # FastAPI API, SQLAlchemy models, Alembic migrations, ML & Gemini services
├── frontend/      # React + TypeScript + Vite + Tailwind CSS v4 + Recharts + Vitest
├── tests/         # Pytest suite + synthetic Indian bank CSV fixtures (tests/fixtures/csv/)
├── docs/          # Audit, architecture, data science, CSV, security, testing & deploy docs
├── .env.example   # Environment variable template (placeholders only)
└── .gitignore
```

## Quick Start (Local Development)

### 1. Configure Environment

```bash
cp .env.example .env
# Optionally set SECRET_KEY and GEMINI_API_KEY in .env
```

### 2. Backend Setup (Terminal 1)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe run.py
```

The API runs at `http://127.0.0.1:8000` (health check: `http://127.0.0.1:8000/api/v1/health`, docs: `http://127.0.0.1:8000/api/docs`).

### 3. Frontend Setup (Terminal 2)

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api` requests automatically to the FastAPI backend.

## Running Tests & CI

Latest verified local results (2026-12-26):

- **Backend (`pytest` + `pytest-cov`):** `33 passed`, `0 failed`, `0 skipped` (**89% coverage**, `2,430 / 2,725` statements)
- **Frontend (`Vitest` on Node `v22.24.0` LTS):** `17 passed`, `0 failed` (zero `EBADENGINE` warnings; `npm ci` `0` vulnerabilities; route-level code splitting keeps main bundle at `218.51 kB` / `70.45 kB` gzip)
- **Database (`Alembic`):** Upgraded cleanly to `0001_initial_schema (head)` on an isolated temporary SQLite test DB
- **Live Gemini API:** `BLOCKED` locally (`GEMINI_API_KEY` unset); defaults to `gemini-3.5-flash-lite` with mocked unit tests and deterministic local fallback
- **CI:** [`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs migrations + backend coverage (Python 3.12) and `npm ci` + `npm test` + `npm run build` (Node 22)

```powershell
# Backend tests with coverage
.\backend\.venv\Scripts\python.exe -m pytest -v --cov=app --cov-report=term-missing

# Frontend clean install, tests, and production build
cd frontend
npm ci
npm test
npm run build
```

## Documentation

- [Initial Project Audit](docs/INITIAL_AUDIT.md)
- [System Architecture](docs/ARCHITECTURE.md)
- [Data Science & Algorithm Methodology](docs/DATA_SCIENCE_METHODOLOGY.md)
- [Indian Bank CSV Compatibility Report](docs/CSV_COMPATIBILITY.md)
- [Security Audit Report](docs/SECURITY_AUDIT.md)
- [Testing Report](docs/TESTING_REPORT.md)
- [Deployment Guide](docs/DEPLOYMENT.md)

> **Privacy Note**: SpendWise AI never asks for internet banking passwords, OTPs, or direct bank logins. Demo data is only loaded when explicitly activated by the user and is clearly labelled and removable at any time.
