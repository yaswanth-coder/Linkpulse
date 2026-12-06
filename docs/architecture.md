# LinkPulse Architecture

## Overview

LinkPulse separates concerns across four layers:

1. **Frontend (Next.js 15 App Router + TypeScript + Tailwind CSS)**
   - Public landing page with live guest URL shortening
   - Authenticated dashboard (`/dashboard`, `/dashboard/links`, `/dashboard/links/new`, `/dashboard/links/[id]/analytics`, `/dashboard/settings`)
   - Centralized API client (`frontend/lib/api-client.ts`) with HttpOnly cookie + refresh token rotation support
2. **API & Business Logic (FastAPI)**
   - **Routers**: `auth`, `urls`, `analytics`, `admin`, `health`, `redirect`
   - **Services**: `auth_service`, `url_service`, `shortcode_service`, `redirect_service`, `analytics_service`, `cache_service`, `qr_service`
   - **Repositories**: `user_repository`, `url_repository`, `click_repository`
   - **Middleware**: Redis-backed rate limiting with in-memory fallback, global JSON exception handling
3. **Database (PostgreSQL + SQLAlchemy 2.x + Alembic)**
   - Normalized tables: `users`, `api_keys`, `refresh_tokens`, `campaigns`, `short_urls`, `abuse_reports`, `click_events`
   - Indexes on `short_code`, `user_id`, `created_at`, and composite analytics indexes on `(short_url_id, clicked_at)`, `(short_url_id, visitor_hash)`, `(short_url_id, country)`, `(short_url_id, device_type)`
4. **Cache & Rate Limiting (Redis)**
   - Cache-aside redirect resolution (`linkpulse:url:{short_code}`) with TTL capped to link expiration
   - Automatic invalidation on link edit, disable, enable, expiration, or deletion
   - Graceful degradation: every Redis operation catches `RedisError` so redirects and APIs continue operating via PostgreSQL if Redis is unreachable.
