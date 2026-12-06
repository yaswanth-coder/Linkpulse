# LinkPulse Deployment Guide

## Production Startup & Migrations

Run database migrations before starting the ASGI worker pool:

```bash
cd backend
alembic upgrade head
gunicorn app.main:app \
  -k uvicorn.workers.UvicornWorker \
  --bind 0.0.0.0:${PORT:-8000} \
  --workers ${WEB_CONCURRENCY:-2} \
  --access-logfile -
```

Verify health after deployment:

```bash
curl -f https://api.yourdomain.com/health
```

---

## Backend Deployment (Render or Railway)

1. **Provision Managed Services**
   - **Managed PostgreSQL 16**: copy the connection string and ensure the SQLAlchemy driver prefix is `postgresql+psycopg://...`.
   - **Managed Redis 7**: copy the `redis://` or `rediss://` connection URL.

2. **Deploy Backend Web Service**
   - Root directory: `backend` (or deploy via `backend/Dockerfile`).
   - Build command (native Python runtime): `pip install -r requirements.txt`
   - Start command:
     ```bash
     alembic upgrade head && gunicorn app.main:app -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:$PORT --workers 2 --access-logfile -
     ```
   - Health check path: `/health`

3. **Required Production Environment Variables (Backend)**
   - `APP_ENV=production`
   - `SECRET_KEY=<32+ char cryptographically random secret>`
   - `DATABASE_URL=postgresql+psycopg://<user>:<pass>@<host>:<port>/<db>`
   - `REDIS_URL=redis://<host>:<port>/0`
   - `SHORT_DOMAIN=https://api.yourdomain.com` (or your custom short-link domain pointing at FastAPI)
   - `FRONTEND_URL=https://app.yourdomain.com`
   - `CORS_ORIGINS=https://app.yourdomain.com`
   - `COOKIE_SECURE=true`
   - `COOKIE_SAMESITE=lax`

> Note: When `APP_ENV=production`, `app/config.py` enforces a non-default `SECRET_KEY` of at least 32 characters and blocks wildcard `*` in `CORS_ORIGINS`.

---

## Frontend Deployment (Vercel)

1. Import the repository into Vercel and set **Root Directory** to `frontend`.
2. Framework preset: **Next.js**.
3. Set environment variable:
   - `NEXT_PUBLIC_API_URL=https://api.yourdomain.com`
4. Build command: `npm run build`
5. Ensure `CORS_ORIGINS` and `FRONTEND_URL` on the backend match the exact Vercel production URL (`https://...`) so HttpOnly cookies and credentialed CORS requests succeed.
