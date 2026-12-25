# SpendWise AI — Production Deployment Guide

## 1. Environment Variables

Copy `.env.example` to `.env` and configure:

| Variable | Production Recommendation |
|---|---|
| `APP_ENV` | `production` (disables Swagger docs exposure) |
| `SECRET_KEY` | Generate with `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `DATABASE_URL` | Managed PostgreSQL URI (`postgresql+psycopg://user:pass@host:5432/spendwise`) |
| `CORS_ORIGINS` | Exact frontend origin(s), e.g. `https://spendwise.yourdomain.com` |
| `GEMINI_API_KEY` | Optional — server-side Google Gemini API key |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` (`gemini-2.5-flash` was deprecated in late 2026) |
| `TRUST_PROXY_HEADERS` | `true` only behind a trusted reverse proxy (Nginx/Render/Railway); default `false` |
| `VITE_API_BASE_URL` | Build-time frontend variable pointing to `https://api.yourdomain.com/api/v1` |

## 2. Database Migration (PostgreSQL)

Install `psycopg[binary]` in the backend environment, set `DATABASE_URL`, and run:

```bash
cd backend
alembic upgrade head
```

## 3. Hosting Options

### Option A: Render / Railway / Fly.io (Backend) + Vercel / Netlify (Frontend)

- **Backend**:
  - Build command: `pip install -r backend/requirements.txt && pip install psycopg[binary]`
  - Start command: `cd backend && alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
  - Health check path: `/api/v1/health`
- **Frontend**:
  - Root directory: `frontend`
  - Build command: `npm ci && npm run build`
  - Publish directory: `dist`
  - Environment variable: `VITE_API_BASE_URL=https://<your-backend-domain>/api/v1`
  - Configure SPA fallback rewrite (`/* -> /index.html` with status 200).

### Option B: Reverse Proxy (Nginx + Gunicorn/Uvicorn) on a VPS

Serve `frontend/dist` statically via Nginx and proxy `/api` to `uvicorn app.main:app --host 127.0.0.1 --port 8000` with HTTPS (Let's Encrypt / Certbot).

## 4. Production Checklist

- Rotate `SECRET_KEY` securely and never commit `.env`.
- Enforce HTTPS everywhere so JWT Bearer tokens are encrypted in transit.
- Schedule regular PostgreSQL backups.
- Monitor rate limits (`RATE_LIMIT_*`) — for multi-instance deployments, move rate limiting to Redis.
