"""Sliding-window rate limiting middleware backed by Redis (fails open when Redis is down)."""

from typing import Optional, Tuple

import jwt
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import get_settings
from app.services.cache_service import cache_service
from app.utils.security import decode_token


def get_client_ip(request: Request) -> str:
    """Extract best-effort client IP respecting X-Forwarded-For."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def _extract_user_subject(request: Request) -> Optional[str]:
    """Best-effort extraction of user ID from Bearer token or cookie without hitting the DB."""
    auth_header = request.headers.get("authorization", "")
    token: Optional[str] = None
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
    elif "access_token" in request.cookies:
        token = request.cookies.get("access_token")

    if not token:
        return None
    try:
        payload = decode_token(token, expected_type="access")
        return str(payload["sub"])
    except (jwt.InvalidTokenError, KeyError):
        return None


def _resolve_rate_limit_bucket(request: Request) -> Optional[Tuple[str, int]]:
    """Determine (redis_key, limit) for routes subject to rate limiting."""
    settings = get_settings()
    path = request.url.path
    method = request.method.upper()
    client_ip = get_client_ip(request)

    if path in {"/health", "/docs", "/redoc", "/openapi.json"}:
        return None

    # Auth endpoints: per IP
    if path.startswith("/api/v1/auth/"):
        return f"rl:auth:{client_ip}", settings.AUTH_RATE_LIMIT_PER_MINUTE

    # Link creation endpoint: per user when authenticated, else per guest IP
    if path == "/api/v1/urls" and method == "POST":
        user_id = _extract_user_subject(request)
        actor = f"user:{user_id}" if user_id else f"ip:{client_ip}"
        return f"rl:create:{actor}", settings.RATE_LIMIT_REQUESTS_PER_MINUTE

    # Public redirect endpoints: per IP
    if not path.startswith("/api/"):
        return f"rl:redirect:{client_ip}", settings.RATE_LIMIT_REQUESTS_PER_MINUTE

    return None


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Redis sliding-window rate limiter; skips limiting when Redis is unavailable."""

    async def dispatch(self, request: Request, call_next):
        bucket = _resolve_rate_limit_bucket(request)
        if bucket is None:
            return await call_next(request)

        key, limit = bucket
        allowed, remaining, retry_after = cache_service.check_sliding_window_rate_limit(
            key=key,
            limit=limit,
            window_seconds=60,
        )
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please try again shortly."},
                headers={"Retry-After": str(retry_after)},
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response
