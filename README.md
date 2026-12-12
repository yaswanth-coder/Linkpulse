# LinkPulse — Short Links. Smarter Insights.

**Production-ready URL shortening and privacy-preserving link analytics SaaS**

Transform long URLs into manageable, trackable short links backed by sub-millisecond Redis cache-aside redirects, SQL-aggregated MySQL 8.0 analytics, multi-layer GeoIP resolution, UTM campaign attribution, QR code generation, and role-based moderation.

[Quick Start](#-quick-start) · [Features](#-features) · [Architecture](#-architecture) · [Screenshots](#-screenshots) · [Database Schema](#-database-schema) · [API Reference](#-api-reference) · [AWS Deployment](#-deployment)

---

## Key Highlights

- ✅ **High-Speed Redirect Engine** — Cache-aside Redis lookups (`link:{code}`) with MySQL fallback, HTTP `302` redirects, and non-blocking `BackgroundTasks` click recording
- ✅ **SQL-Aggregated Real-Time Analytics** — Daily & hourly traffic charts, device/browser/OS/referrer breakdowns, and unique visitor estimation directly in SQL
- ✅ **Multi-Layer GeoIP Resolution** — Supports local MaxMind/DB-IP `.mmdb` databases, trusted reverse-proxy headers (`CF-IPCountry`, `X-Vercel-IP-*`), and cached HTTP GeoIP fallback
- ✅ **Privacy-First Visitor Tracking** — Raw IP addresses are never stored; unique visitors are estimated using salted daily SHA-256 hashes
- ✅ **Custom Aliases, Expiry & Password Locks** — Reserve custom slugs (3–32 chars), set UTC expirations (`410 Gone`), disable/enable links (`403 Forbidden`), or protect links with Argon2 passwords (`POST /{code}/verify`)
- ✅ **Instant PNG & SVG QR Codes** — Generate and download vector/raster QR codes encoded directly to your live short URLs
- ✅ **UTM Campaign Attribution** — Compare marketing performance across `utm_source`, `utm_medium`, `utm_campaign`, `utm_content`, and `utm_term`
- ✅ **Streamed CSV Analytics Export** — Formula-injection-safe streaming CSV downloads across custom date ranges (`24h`, `7d`, `30d`, `90d`, custom start/end)
- ✅ **Production-Hardened Security** — Argon2 password hashing, JWT + rotating refresh tokens in `HttpOnly` cookies, CSRF Origin/Referer checks, fail-open Redis rate limiting, and `X-API-Key` automation support
- ✅ **Single-EC2 + AWS RDS Ready** — Includes `docker-compose.prod.yml` (Gunicorn + Next.js standalone + internal Redis), TLS reverse proxy docs, and GitHub Actions CI

---

## Why This Project?

Basic URL shorteners map one slug to one destination and stop there. Production teams need sub-second redirect latency, ownership isolation, GDPR-friendly analytics without storing PII/raw IPs, defense against SSRF/open-redirect abuse, and clear visibility into which campaigns, devices, and geographies actually drive engagement.

**LinkPulse** delivers the complete stack end-to-end—clean layered FastAPI architecture (`router -> service -> repository -> model`), Next.js App Router dashboard with Recharts visualizations, Redis resilience (degrades gracefully if cache is offline), and turnkey Docker + AWS EC2/RDS deployment.

---

## Demo Flow

```text
Shorten URL (Custom alias / Base62) ──▶ Redis Cache + MySQL 8.0 ──▶ Visit /{short_code}
                                                                          │
   Analytics Dashboard & CSV Export ◀── Background Click Worker ◀── 302 Redirect
   (Country, City, Device, Browser, Referrer, UTM, Bot Flagging)
```

---

## Features

### 🔗 URL Shortening & Management
- **Cryptographic Base62 Codes**: Uses Python's `secrets` module (7 characters by default) with a database uniqueness constraint and up to 5 collision retries on `IntegrityError`
- **Custom Aliases**: 3–32 alphanumeric/hyphen/underscore aliases with automatic reserved-route blocking (`api`, `dashboard`, `login`, `register`, `settings`, `admin`, `docs`, `health`)
- **Strict URL Validation**: Rejects `javascript:`, `data:`, `file:`, `ftp:`, missing hosts, URLs exceeding 2048 characters, and self-referential loops pointing back to `SHORT_DOMAIN`
- **Full Link Lifecycle**: Search, filter (`active`, `disabled`, `expired`, date ranges), sort (`created_at`, `click_count`), edit metadata/expiry, disable/enable, or delete (invalidating Redis cache immediately)

### ⚡ Redirect Engine (`GET /{short_code}`)
- **Cache-Aside Redis Lookup**: Reads `link:{code}` in memory first, falling back to MySQL cleanly and failing open if Redis goes down
- **Accurate HTTP Semantics**:
  - `302 Found` for active links (ensuring browsers never permanently cache redirects and bypass analytics)
  - `403 Forbidden` with branded HTML error page for disabled links
  - `410 Gone` with branded HTML error page for expired links
  - `401 Unauthorized` with branded Argon2 password-unlock form (`POST /{code}/verify` body; passwords never appear in URL query strings)
  - `404 Not Found` for unknown or invalid slugs

### 📊 Real-Time Analytics & Privacy
- **Zero Raw IPs Stored**: Visitor uniqueness is computed via salted daily hashes (`compute_visitor_hash(ip, user_agent)`), keeping `click_events` PII-free
- **Bot Detection**: Parses `User-Agent` headers via `user-agents` to separate human clicks from automated crawler/bot traffic
- **Rich Breakdowns (SQL Aggregated)**:
  - Daily time series (`total clicks`, `human clicks`, `unique visitors`)
  - 24-hour UTC traffic distribution
  - Device types (`Desktop`, `Mobile`, `Tablet`, `Bot`, `Unknown`)
  - Browsers, Operating Systems, and normalized Referrers (`Google`, `LinkedIn`, `Instagram`, `Facebook`, `WhatsApp`, `Direct`, `Other`)
  - Countries & Cities via multi-layer GeoIP (`MaxMind/DB-IP .mmdb` -> trusted reverse-proxy geo headers -> cached HTTP GeoIP lookup -> dev localhost fallback)
- **CSV Injection-Safe Exports**: `GET /api/v1/urls/{url_id}/analytics/export` streams rows directly from SQL queries while neutralizing leading `=`, `+`, `-`, `@` characters

### 🛡️ Authentication, Security & Moderation
- **Dual Auth Support**: `HttpOnly`, `SameSite=Lax` cookies (`Secure` enforced in production) paired with Bearer JWTs, plus scoped `X-API-Key` tokens (`lp_live_...`, SHA-256 hashed at rest)
- **Sliding-Window Rate Limiting**: Redis-backed rate limits returning `429 Too Many Requests` + `Retry-After` headers across auth, link creation, and redirects (fail-open when Redis is unavailable)
- **CSRF & Security Headers**: Blocks cross-site state-changing cookie requests via `Origin` / `Referer` / `Sec-Fetch-Site` checks and sets `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Cache-Control: no-store`, and `Strict-Transport-Security` (in production)
- **Abuse Reporting & Admin Console**: Public link reporting (`POST /api/v1/reports`) and role-protected `/dashboard/admin` moderation tools

---

## Architecture

```text
Browser / Mobile Client
   │
   ├── Dashboard UI (HTTPS) ──────────▶ Next.js 15 Frontend (:3000)
   │                                           │ REST API + HttpOnly Cookies
   └── Short Link Visit (GET /{code}) ─────────▼
                                        FastAPI + Gunicorn/Uvicorn (:8000)
                                               │
                 ┌─────────────────────────────┼─────────────────────────────┐
                 │                             │                             │
                 ▼                             ▼                             ▼
      RateLimit / CSRF / Auth         CacheService (Redis 7)       Service -> Repository
      SecurityHeadersMiddleware       - link:{code} redirect       - ShortUrl / ClickEvent
                                      - sliding-window ratelimit   - SQL Aggregations
                                                                             │
                                                                             ▼
                                                                      MySQL 8.0 / RDS
```

```mermaid
flowchart LR
    Client["Browser / Mobile / API Client"] -->|"Next.js Dashboard (:3000)"| Frontend["Next.js 15 App Router"]
    Client -->|"GET /{short_code} (302)"| Backend["FastAPI + Gunicorn (:8000)"]
    Frontend -->|"REST + HttpOnly Cookies"| Backend
    Backend -->|"Cache-Aside & Rate Limit"| Redis["Redis 7 (:6379)"]
    Backend -->|"SQLAlchemy 2.x + Alembic"| MySQL["MySQL 8.0 / AWS RDS (:3306)"]
```

See [docs/architecture.md](docs/architecture.md) for full details on module boundaries (`router -> service -> repository -> model`).

---

## Screenshots

> All screenshots below were captured directly from the live running LinkPulse application (`localhost:3000` + `localhost:8000` backed by MySQL).

### Landing Page & Instant Shortener (`/`)
Shorten URLs immediately from the hero bar with validation and one-click copy:

![LinkPulse Landing Page](docs/screenshots/landing.png)

### Main Overview Dashboard (`/dashboard`)
Account-wide KPIs, daily Clicks Over Time area chart, Device Distribution donut chart, Top-Performing Links, Referrer Distribution, Top Countries, Top Cities, and Recent Links:

![LinkPulse Main Dashboard](docs/screenshots/dashboard.png)

### Link Analytics (`/dashboard/links/[id]/analytics`)
Granular per-link insights with period filters (`24h`, `7d`, `30d`, `90d`, custom dates), CSV export, 24h UTC Hourly Traffic, Devices, Referrers, Browsers, Operating Systems, Countries, and Cities:

![LinkPulse Link Analytics](docs/screenshots/analytics.png)

### My Links Management Console (`/dashboard/links`)
Search, filter by status (`active`, `disabled`, `expired`) or creation date, sort, copy short URLs, generate PNG/SVG QR codes, edit, disable, or delete links:

![LinkPulse My Links](docs/screenshots/links.png)

### Create Short Link & UTM Builder (`/dashboard/links/new`)
Configure custom aliases, optional expiration dates, Argon2 link passwords, and full UTM campaign attribution parameters:

![LinkPulse Create Short Link](docs/screenshots/create-link.png)

### UTM Campaign Attribution (`/dashboard/campaigns`)
Compare campaign performance across `utm_campaign`, `utm_source`, `utm_medium`, link count, total clicks, and estimated unique visitors:

![LinkPulse UTM Campaigns](docs/screenshots/campaigns.png)

### Settings & API Keys (`/dashboard/settings`)
Update profile defaults, rotate passwords (revoking active refresh sessions), manage hashed `X-API-Key` credentials, or delete your account:

![LinkPulse Settings](docs/screenshots/settings.png)

### Authentication (`/login`)
Clean cookie-backed JWT login flow with client validation and refresh token rotation:

![LinkPulse Login](docs/screenshots/login.png)

### Interactive OpenAPI / Swagger Docs (`/docs`)
Full OpenAPI 3.1 API specification served automatically by FastAPI:

![LinkPulse Swagger API Docs](docs/screenshots/api-docs.png)

---

## Quick Start

### Prerequisites
- **Python 3.12+** (or Docker)
- **Node.js 20+**
- **MySQL 8.0**
- **Redis 7** (optional in development — rate limiting & cache fail open cleanly if Redis is stopped)

### Option 1: Full Stack with Docker Compose (Recommended)

```bash
git clone https://github.com/yaswanth-coder/Linkpulse.git
cd Linkpulse

cp .env.example .env
cp frontend/.env.example frontend/.env.local

docker compose up --build
```

Open:
- **Web Dashboard**: `http://localhost:3000`
- **Backend API & Swagger Docs**: `http://localhost:8000/docs`
- **Health Check**: `http://localhost:8000/health`

### Option 2: Manual Local Development

1. **Start MySQL and Redis** (or point `.env` at your local MySQL 8.0 instance):
   ```bash
   docker compose up -d mysql redis
   ```

2. **Setup & Run Backend**:
   ```bash
   cd backend
   python -m venv .venv
   # Linux/macOS:
   source .venv/bin/activate
   # Windows PowerShell:
   # .\.venv\Scripts\Activate.ps1

   pip install -r requirements.txt
   alembic upgrade head
   uvicorn app.main:app --reload --port 8000
   ```

3. **Setup & Run Frontend**:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```

---

## Project Structure

```text
linkpulse/
├── .github/workflows/
│   └── ci.yml                       # GitHub Actions CI (MySQL 8 + Redis 7 + Pytest + Next.js checks)
├── backend/
│   ├── alembic/                     # Alembic migrations (0001_initial_schema.py)
│   ├── app/
│   │   ├── middleware/
│   │   │   ├── csrf.py              # Origin / Referer / Sec-Fetch-Site CSRF protection
│   │   │   ├── error_handler.py     # Global safe JSON error responses (zero stack trace leaks)
│   │   │   ├── rate_limit.py        # Redis sliding-window rate limiter & trusted CIDR proxy extraction
│   │   │   └── security_headers.py  # HSTS, X-Frame-Options, X-Content-Type-Options, Referrer-Policy
│   │   ├── models/                  # SQLAlchemy 2.x models (User, ApiKey, RefreshToken, ShortUrl, Campaign, ClickEvent, AbuseReport)
│   │   ├── repositories/            # Pure SQL & ORM data access layer
│   │   ├── routers/                 # FastAPI endpoints (health, auth, urls, analytics, admin, redirect)
│   │   ├── schemas/                 # Pydantic v2 validation schemas
│   │   ├── services/                # Business logic, CacheService, GeoIP, analytics & CSV export
│   │   ├── utils/                   # Base62 generator, Argon2/JWT helpers, URL validator, UA parser, GeoIP, QR generator
│   │   ├── config.py                # Pydantic settings & production safety validators
│   │   ├── database.py              # SQLAlchemy engine & session dependency
│   │   └── main.py                  # FastAPI app factory
│   ├── tests/                       # 37 automated Pytest tests
│   ├── Dockerfile                   # Non-root Python 3.12 + Gunicorn/Uvicorn production image
│   ├── locustfile.py                # Locust redirect load test
│   └── requirements.txt
├── frontend/
│   ├── app/                         # Next.js 15 App Router pages (/, /login, /register, /dashboard/*, /[short_code])
│   ├── components/                  # Charts (Recharts), dashboard sidebar, link modals, UI primitives
│   ├── hooks/                       # AuthContext & ThemeContext
│   ├── lib/                         # Centralized api-client.ts, Zod validators, token & timezone helpers
│   ├── types/                       # TypeScript domain interfaces
│   ├── __tests__/                   # Vitest + React Testing Library test suite
│   └── Dockerfile                   # Non-root multi-stage Next.js standalone image
├── docs/
│   ├── screenshots/                 # Real live browser screenshots embedded above
│   ├── architecture.md              # Layering & system design overview
│   ├── aws-deployment.md            # Complete AWS EC2 + RDS MySQL + Nginx + Certbot guide
│   ├── deployment.md                # Render / Railway / Vercel deployment notes
│   └── load-test.md                 # Locust performance testing instructions
├── docker-compose.yml               # Local development stack (MySQL + Redis + Backend + Frontend)
├── docker-compose.prod.yml          # AWS EC2 production stack (Redis + Backend + Frontend -> RDS MySQL)
├── .env.example
├── backend/.env.production.example
└── frontend/.env.production.example
```

---

## Database Schema

Defined cleanly in SQLAlchemy 2.x and managed with Alembic (`utf8mb4` on MySQL 8.0):

| Table | Purpose | Key Columns & Indexes |
| --- | --- | --- |
| `users` | Registered accounts | `id` (UUID PK), `name`, `email` (unique), `password_hash`, `role`, `is_active`, `default_expiration_days` |
| `api_keys` | Programmatic API access | `id` (UUID PK), `user_id` (FK -> `users`), `name`, `key_prefix`, `key_hash` (unique), `revoked_at` |
| `refresh_tokens` | Session token rotation | `id` (UUID PK), `user_id` (FK -> `users`), `token_hash` (unique), `expires_at`, `revoked_at` |
| `campaigns` | Campaign metadata | `id` (UUID PK), `user_id` (FK -> `users`), `name`, `source`, `medium`, `campaign` |
| `short_urls` | Shortened links | `id` (UUID PK), `user_id`, `campaign_id`, `original_url`, `short_code` (unique), `is_custom_alias`, `expires_at`, `is_active`, `click_count`, `password_hash`, UTM fields |
| `click_events` | Privacy-safe click telemetry | `id` (BigInt PK), `short_url_id` (FK -> `short_urls`), `clicked_at`, `country`, `city`, `device_type`, `browser`, `operating_system`, `referrer`, `visitor_hash`, `is_bot`, UTM fields |
| `abuse_reports` | Public abuse reports | `id` (UUID PK), `short_url_id` (FK -> `short_urls`), `reason`, `reporter_email`, `status`, `created_at` |

---

## API Reference

Interactive docs are available at `http://localhost:8000/docs` and `http://localhost:8000/redoc`.

### Public & Redirect Endpoints
| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/health` | Database & Redis connectivity health check (`200` / `503`) |
| `GET` | `/{short_code}` | Cache-aside `302` redirect + background click recording (or branded `401`/`403`/`404`/`410`) |
| `POST` | `/{short_code}/verify` | Unlock password-protected link via HTML form submission |
| `POST` | `/api/v1/redirect/{short_code}/verify` | Unlock password-protected link via JSON API |
| `POST` | `/api/v1/reports` | Submit an abuse report by short code |

### Authentication & Account (`/api/v1/auth`)
| Method | Endpoint | Description |
| --- | --- | --- |
| `POST` | `/api/v1/auth/register` | Register account & issue `HttpOnly` JWT cookies |
| `POST` | `/api/v1/auth/login` | Authenticate & rotate refresh token |
| `POST` | `/api/v1/auth/refresh` | Refresh access token cleanly |
| `POST` | `/api/v1/auth/logout` | Revoke refresh token & clear auth cookies |
| `GET` | `/api/v1/auth/me` | Fetch current user profile |
| `PATCH` | `/api/v1/auth/me` | Update profile name or default link expiration |
| `POST` | `/api/v1/auth/change-password` | Update password & revoke active sessions |
| `DELETE` | `/api/v1/auth/account` | Permanently delete user account & links |
| `GET` / `POST` / `DELETE` | `/api/v1/auth/api-keys` | List, create (`lp_live_...`), and revoke `X-API-Key` credentials |

### Link Management (`/api/v1/urls`)
| Method | Endpoint | Description |
| --- | --- | --- |
| `POST` | `/api/v1/urls` | Create short link (authenticated user or guest) |
| `GET` | `/api/v1/urls` | Paginated list with search, status filter, date bounds, and sorting |
| `GET` | `/api/v1/urls/dashboard` | Account-wide overview metrics (KPIs, daily clicks, devices, referrers, countries, cities) |
| `GET` | `/api/v1/urls/campaigns` | SQL-aggregated UTM campaign performance comparison |
| `GET` / `PATCH` / `DELETE` | `/api/v1/urls/{url_id}` | Inspect, update, or delete an owned short link |
| `POST` | `/api/v1/urls/{url_id}/disable` | Disable link (`403` on redirect) and invalidate Redis cache |
| `POST` | `/api/v1/urls/{url_id}/enable` | Re-enable link and invalidate Redis cache |
| `POST` | `/api/v1/urls/{url_id}/qr` | Generate Base64 PNG or UTF-8 SVG QR code for the short URL |

### Per-Link Analytics (`/api/v1/urls/{url_id}/analytics`)
| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/v1/urls/{url_id}/analytics` | Full summary (`period=24h\|7d\|30d\|90d` or custom `start_date`/`end_date`) |
| `GET` | `/api/v1/urls/{url_id}/analytics/daily` | Daily click & unique visitor time series |
| `GET` | `/api/v1/urls/{url_id}/analytics/hourly` | 24-hour UTC traffic breakdown |
| `GET` | `/api/v1/urls/{url_id}/analytics/devices` | Device breakdown |
| `GET` | `/api/v1/urls/{url_id}/analytics/browsers` | Browser breakdown |
| `GET` | `/api/v1/urls/{url_id}/analytics/os` | Operating system breakdown |
| `GET` | `/api/v1/urls/{url_id}/analytics/referrers` | Normalized traffic source / referrer breakdown |
| `GET` | `/api/v1/urls/{url_id}/analytics/countries` | Country breakdown |
| `GET` | `/api/v1/urls/{url_id}/analytics/cities` | City & country breakdown |
| `GET` | `/api/v1/urls/{url_id}/analytics/export` | Streamed, formula-injection-safe CSV download |

### Admin Moderation (`/api/v1/admin`)
| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/v1/admin/stats` | Platform-wide users, links, clicks, and pending reports |
| `GET` | `/api/v1/admin/reports` | List abuse reports |
| `POST` | `/api/v1/admin/reports/{report_id}/resolve` | Resolve report and optionally disable offending URL |
| `POST` | `/api/v1/admin/urls/{url_id}/disable` | Disable any reported short link |
| `GET` / `POST` | `/api/v1/admin/users` | List users or toggle account active status |

---

## Configuration

| Variable | Scope | Default / Example | Description |
| --- | --- | --- | --- |
| `APP_ENV` | Backend | `development` | Set `production` to enforce strong secrets, `Secure` cookies, and proxy trust |
| `DATABASE_URL` | Backend | `mysql+pymysql://user:password@localhost:3306/linkpulse` | MySQL 8.0 / AWS RDS SQLAlchemy connection string |
| `REDIS_URL` | Backend | `redis://localhost:6379/0` | Redis URL for redirect caching and rate limiting |
| `SECRET_KEY` | Backend | `change-me` | JWT & visitor-hash signing secret (minimum 32 chars enforced in production) |
| `SHORT_DOMAIN` | Backend | `http://localhost:8000` | Public base URL for generated short links and QR codes |
| `FRONTEND_URL` | Backend | `http://localhost:3000` | Primary frontend origin for CORS and CSRF validation |
| `CORS_ORIGINS` | Backend | `http://localhost:3000` | Comma-separated allowed origins (wildcard `*` rejected) |
| `SHORT_CODE_LENGTH` | Backend | `7` | Generated Base62 short code length (`4`–`16`) |
| `CACHE_TTL_SECONDS` | Backend | `3600` | Redis redirect cache TTL in seconds |
| `COOKIE_SECURE` | Backend | `false` | Send auth cookies over HTTPS only (forced `true` in `production`) |
| `COOKIE_SAMESITE` | Backend | `lax` | SameSite cookie policy (`lax` / `strict` / `none`) |
| `TRUST_PROXY_HEADERS` | Backend | `false` | Trust `X-Forwarded-For` and proxy GeoIP headers from `TRUSTED_PROXY_IPS` (defaults `true` in `production`) |
| `TRUSTED_PROXY_IPS` | Backend | `127.0.0.1,::1,172.16.0.0/12` | Trusted proxy IPs / CIDR subnets |
| `GEOIP_DB_PATH` | Backend | `./data/GeoLite2-City.mmdb` | Optional MaxMind GeoLite2 / DB-IP City `.mmdb` file |
| `GEOIP_HTTP_FALLBACK` | Backend | `true` | Cached HTTP GeoIP lookup when `.mmdb` is absent |
| `GEOIP_RESOLVE_LOCAL_HOST` | Backend | `true` | Resolve loopback IP to host egress location in `development` only |
| `RATE_LIMIT_REQUESTS_PER_MINUTE` | Backend | `120` | Sliding-window limit for redirect and link creation endpoints |
| `AUTH_RATE_LIMIT_PER_MINUTE` | Backend | `20` | Sliding-window limit for auth routes |
| `NEXT_PUBLIC_API_URL` | Frontend | `http://localhost:8000` | Public backend API URL (passed at Docker build time for production) |

---

## Security Controls

| Control | Implementation |
| --- | --- |
| **Password & Key Storage** | Argon2 (`argon2-cffi`) for user & link passwords; SHA-256 hashed `lp_live_` API keys and refresh tokens |
| **Cookie & Token Auth** | `HttpOnly`, `SameSite=Lax`, `Secure` (enforced in production) cookies + short-lived JWT access tokens + rotating refresh tokens |
| **Ownership Isolation** | Scoped repository queries return `404 Not Found` across link CRUD, QR generation, and all analytics endpoints for non-owners |
| **URL & SSRF Safety** | Validates `http`/`https`, rejects script/file/self-loop schemes; backend never fetches destination URLs server-side |
| **Anti-Spoofing & Rate Limits** | CIDR-checked `TRUSTED_PROXY_IPS` prevents `X-Forwarded-For` bypass; Redis sliding window fails open if cache is offline |
| **Output & CSV Hardening** | Branded HTML responses escape dynamic values via `html.escape`; QR SVGs render via encoded data URI (`<img>`); CSV export neutralizes `= + - @` cells |

---

## Testing & Verification

Run backend Pytest suite:
```bash
cd backend
pytest -q
```

Run backend linters & static analysis:
```bash
cd backend
ruff check app tests
mypy app
```

Run frontend lint, typecheck, unit tests, and production build:
```bash
cd frontend
npm run lint
npm run typecheck
npm test
npm run build
```

Run Locust redirect load test (see [docs/load-test.md](docs/load-test.md)):
```bash
cd backend
locust -f locustfile.py --headless -u 50 -r 10 -t 30s --host http://localhost:8000
```

---

## Tech Stack

| Layer | Technology |
| --- | --- |
| **Frontend** | Next.js 15 (App Router), React 18, TypeScript, Tailwind CSS, shadcn/ui primitives, Recharts, Lucide Icons, React Hook Form + Zod |
| **Backend** | Python 3.12, FastAPI, Gunicorn + Uvicorn Workers, Pydantic v2, SQLAlchemy 2.x, Alembic |
| **Database & Cache** | MySQL 8.0 (`pymysql` + `cryptography`), Redis 7 (`redis-py`) |
| **Security & Auth** | `PyJWT`, `argon2-cffi`, CORS + CSRF + Security Headers + Sliding-Window Rate Limiting |
| **Telemetry & Utilities** | `geoip2`, `httpx` GeoIP fallback, `user-agents`, `qrcode[pil]`, Pillow |
| **Testing & CI** | Pytest, Vitest, React Testing Library, Ruff, Mypy, ESLint, Locust, GitHub Actions |
| **Containers & Cloud** | Docker, Docker Compose, AWS EC2, Amazon RDS MySQL 8.0, Nginx + Certbot |

---

## Deployment

### Single AWS EC2 Instance + Amazon RDS MySQL 8.0
LinkPulse includes a dedicated production Compose definition ([docker-compose.prod.yml](docker-compose.prod.yml)) binding `backend` (`gunicorn` + Uvicorn workers) strictly to `127.0.0.1:8000` and `frontend` strictly to `127.0.0.1:3000` behind Nginx TLS, with an internal `redis` container and external RDS MySQL:

```bash
cp backend/.env.production.example backend/.env.production
cp frontend/.env.production.example frontend/.env.production
docker compose -f docker-compose.prod.yml --env-file ./frontend/.env.production up -d --build
```

Follow the complete step-by-step guide in [docs/aws-deployment.md](docs/aws-deployment.md) (AWS account safety, RDS MySQL setup, Elastic IP, 2 GB Next.js build swap, Nginx + Certbot HTTPS, post-deploy smoke tests, and MySQL Workbench SSH tunneling). For PaaS deployments (Render / Railway + Vercel), see [docs/deployment.md](docs/deployment.md).

---

## Roadmap

- Custom domain CNAME verification per workspace
- Dedicated async click-ingestion worker queue (e.g., Celery / Redis Streams) for extreme write bursts
- Webhook notifications for click milestone and link-expiry alerts
- Multi-user team workspaces with RBAC permissions
- Click heatmap & regional map visualizations

---

## License

MIT © 2026 [Yaswanth Kumar](https://github.com/yaswanth-coder)
