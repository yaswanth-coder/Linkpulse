# LinkPulse - Short Links. Smarter Insights.

## Overview

LinkPulse is a full-stack URL shortening and link analytics SaaS platform built with **Next.js 15**, **TypeScript**, **FastAPI**, **PostgreSQL**, and **Redis**. Users can shorten URLs, manage custom aliases, configure expiration dates and password protection, generate PNG/SVG QR codes, track UTM campaigns, and analyze visitor traffic with SQL-aggregated analytics and streamed CSV exports.

## Features

- **URL Shortening Engine**: Cryptographic 7-character Base62 short codes (`secrets`), PostgreSQL uniqueness constraint with up to 5 collision retries, 3–32 character custom aliases, reserved-route blocking, and strict `http`/`https` validation (`urllib.parse`) rejecting `SHORT_DOMAIN` loops.
- **Redirect System (`GET /{short_code}`)**: Cache-aside Redis lookup (`link:{code}`) with PostgreSQL fallback, HTTP 302 temporary redirects, active/disabled checks (`403`), UTC expiration checks (`410`), optional Argon2 password protection (`401` + branded prompt), and non-blocking `BackgroundTasks` click recording.
- **Authentication & Security**: Argon2 password hashing (`argon2-cffi`), JWT access tokens (`PyJWT`) + rotating refresh tokens in `HttpOnly`, `SameSite=Lax` cookies, API keys (`X-API-Key`), Redis sliding-window rate limiting (fail-open if Redis is unavailable), strict CORS, HTTP security headers, and `404` ownership isolation.
- **Advanced Analytics**: SQL-aggregated total clicks, human vs bot counts, privacy-preserving daily visitor hash estimates (raw IPs are never stored), daily (`date_trunc`) and hourly traffic, device/browser/OS/referrer/country/city breakdowns, UTM campaign comparison, and streamed CSV export.
- **QR Code Generation**: Downloadable PNG and SVG QR codes encoding the live short URL.
- **Abuse Reporting & Admin Moderation**: Public abuse reporting (`POST /api/v1/reports`) and role-protected admin endpoints (`/api/v1/admin/*`).

## Tech Stack

- **Frontend**: Next.js 15 (App Router), React 18, TypeScript, Tailwind CSS, shadcn/ui primitives, Lucide Icons, Recharts, React Hook Form, Zod, Vitest + React Testing Library
- **Backend**: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic, Gunicorn + Uvicorn workers, PyJWT, Argon2-cffi, `qrcode`, `user-agents`, `geoip2`, Pytest, Locust
- **Data & Caching**: PostgreSQL 16, Redis 7
- **Infra & CI**: Docker Compose, GitHub Actions

## Architecture

```mermaid
flowchart LR
    Browser["Browser / Client"] -->|"Dashboard UI"| Frontend["Next.js 15 App (:3000)"]
    Browser -->|"GET /{code} Redirect"| Backend["FastAPI + Gunicorn (:8000)"]
    Frontend -->|"REST API + HttpOnly Cookies"| Backend
    Backend -->|"Cache-Aside & Sliding Window"| Redis["Redis 7 (:6379)"]
    Backend -->|"SQLAlchemy 2.x / Alembic"| Postgres["PostgreSQL 16 (:5432)"]
```

See [docs/architecture.md](docs/architecture.md) for module layering (`router -> service -> repository -> model`).

## Folder Structure

```
linkpulse/
├── .github/workflows/ci.yml  # GitHub Actions CI (Postgres + Redis + Frontend checks)
├── backend/
│   ├── alembic/              # Database migrations
│   ├── app/
│   │   ├── middleware/       # Rate limiting, security headers, global error handler
│   │   ├── models/           # SQLAlchemy 2.x ORM models
│   │   ├── repositories/     # Database queries and SQL aggregations
│   │   ├── routers/          # FastAPI API and redirect routes
│   │   ├── schemas/          # Pydantic v2 request/response models
│   │   ├── services/         # Business logic services
│   │   └── utils/            # Security, URL validation, UA parsing, GeoIP
│   ├── tests/                # Pytest test suite
│   ├── alembic.ini
│   ├── Dockerfile
│   ├── locustfile.py         # Redirect endpoint Locust load test
│   ├── pytest.ini
│   └── requirements.txt
├── frontend/
│   ├── app/                  # Next.js App Router pages & redirect forwarder
│   ├── components/           # UI primitives, layout, landing, analytics charts
│   ├── hooks/                # Auth & theme React contexts
│   ├── lib/                  # Centralized API client, Zod validators, auth utils
│   ├── types/                # TypeScript domain interfaces
│   ├── __tests__/            # Vitest + Testing Library component/flow tests
│   └── Dockerfile
├── docs/
│   ├── architecture.md
│   ├── deployment.md
│   └── load-test.md
├── docker-compose.yml
└── .env.example
```

## Installation

1. Copy environment templates:
   ```bash
   cp .env.example .env
   cp frontend/.env.example frontend/.env.local
   ```
2. Install backend dependencies:
   ```bash
   cd backend
   python -m venv .venv
   source .venv/bin/activate  # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. Install frontend dependencies:
   ```bash
   cd ../frontend
   npm install
   ```

## Environment Variables

| Variable | Description | Default / Example |
| --- | --- | --- |
| `APP_ENV` | `development` or `production` | `development` |
| `DATABASE_URL` | PostgreSQL connection string | `postgresql+psycopg://user:password@localhost:5432/linkpulse` |
| `REDIS_URL` | Redis connection URL | `redis://localhost:6379/0` |
| `SECRET_KEY` | Signing secret for JWT and visitor hashes (32+ chars in prod) | `change-me` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | JWT access token TTL in minutes | `30` |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Refresh token TTL in days | `7` |
| `SHORT_DOMAIN` | Public domain used in generated short URLs | `http://localhost:8000` |
| `FRONTEND_URL` | Primary frontend origin | `http://localhost:3000` |
| `SHORT_CODE_LENGTH` | Default Base62 code length | `7` |
| `CACHE_TTL_SECONDS` | Redis redirect cache TTL in seconds | `3600` |
| `CORS_ORIGINS` | Allowed frontend origin(s), no `*` | `http://localhost:3000` |
| `COOKIE_SECURE` | Send cookies over HTTPS only | `false` (`true` in prod) |
| `ALLOW_GUEST_SHORTENING` | Allow unauthenticated link creation | `true` |
| `GEOIP_DB_PATH` | Optional MaxMind GeoLite2 City `.mmdb` path | `./data/GeoLite2-City.mmdb` |
| `RATE_LIMIT_REQUESTS_PER_MINUTE` | Sliding-window limit for redirect & link creation | `120` |
| `AUTH_RATE_LIMIT_PER_MINUTE` | Sliding-window limit per IP on `/api/v1/auth/*` | `20` |
| `NEXT_PUBLIC_API_URL` | Frontend API base URL | `http://localhost:8000` |

## Database Setup

Start PostgreSQL and Redis via Docker:

```bash
docker compose up -d postgres redis
```

## Migrations

Apply Alembic migrations from `backend/`:

```bash
cd backend
alembic upgrade head
```

Generate a new revision after model edits:

```bash
alembic revision --autogenerate -m "describe change"
```

## Local Development

Run the full stack with Docker Compose:

```bash
docker compose up --build
```

Or run services individually:

```bash
# Terminal 1 (Backend)
cd backend
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# Terminal 2 (Frontend)
cd frontend
npm run dev
```

## API Documentation

When the backend is running:

- **Swagger UI**: `http://localhost:8000/docs`
- **ReDoc**: `http://localhost:8000/redoc`
- **OpenAPI JSON**: `http://localhost:8000/openapi.json`
- **Health Check**: `GET http://localhost:8000/health`

## Testing

Backend Pytest suite:

```bash
cd backend
pytest
```

Frontend lint, typecheck, tests, and production build:

```bash
cd frontend
npm run lint
npm run typecheck
npm test
npm run build
```

Load testing (see [docs/load-test.md](docs/load-test.md)):

```bash
cd backend
locust -f locustfile.py --headless -u 50 -r 10 -t 30s --host http://localhost:8000
```

## Deployment

Production backend startup command:

```bash
alembic upgrade head && gunicorn app.main:app -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:${PORT:-8000} --workers ${WEB_CONCURRENCY:-2} --access-logfile -
```

See [docs/deployment.md](docs/deployment.md) for full step-by-step instructions covering **Render / Railway** (backend, managed PostgreSQL, managed Redis) and **Vercel** (Next.js frontend).

## Screenshots

Store dashboard and analytics screenshots under `docs/screenshots/`.

## Future Improvements

- Custom domain CNAME verification per workspace
- Lightweight async click-ingestion worker queue
- Webhook notifications for click milestone alerts
- Multi-user team workspaces with granular permissions
