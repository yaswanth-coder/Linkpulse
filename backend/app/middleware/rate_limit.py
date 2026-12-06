"""Sliding-window rate limiting middleware backed by Redis (fails open when Redis is down)."""

import ipaddress
from typing import Dict, Optional, Tuple

import jwt
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import get_settings
from app.services.cache_service import cache_service
from app.utils.security import decode_token


def _is_valid_ip(value: str) -> bool:
    try:
        ipaddress.ip_address(value)
        return True
    except ValueError:
        return False


def _ip_matches_trusted(ip_str: str, trusted_entries: set[str]) -> bool:
    if not trusted_entries:
        return True
    if "*" in trusted_entries or ip_str in trusted_entries:
        return True
    try:
        ip_obj = ipaddress.ip_address(ip_str)
    except ValueError:
        return False
    for entry in trusted_entries:
        if "/" not in entry:
            continue
        try:
            if ip_obj in ipaddress.ip_network(entry, strict=False):
                return True
        except ValueError:
            continue
    return False


def _is_trusted_proxy(request: Request) -> bool:
    direct_ip = request.client.host if request.client and request.client.host else "unknown"
    settings = get_settings()
    if not settings.TRUST_PROXY_HEADERS:
        return False
    return _ip_matches_trusted(direct_ip, settings.trusted_proxy_ips_set)


def get_trusted_geo_headers(request: Request) -> Optional[Dict[str, str]]:
    """Extract reverse-proxy geolocation headers only when request comes from a trusted proxy."""
    if not _is_trusted_proxy(request):
        return None
    keys = (
        "cf-ipcountry",
        "cf-ipcity",
        "x-vercel-ip-country",
        "x-vercel-ip-city",
        "x-geo-country",
        "x-geo-city",
    )
    extracted = {k: request.headers[k] for k in keys if k in request.headers and request.headers[k]}
    return extracted or None


def get_client_ip(request: Request) -> str:
    """Extract client IP safely; only trust X-Forwarded-For from configured trusted proxies."""
    direct_ip = request.client.host if request.client and request.client.host else "unknown"
    settings = get_settings()

    if not _is_trusted_proxy(request):
        return direct_ip

    trusted_proxies = settings.trusted_proxy_ips_set
    forwarded = request.headers.get("x-forwarded-for")
    if not forwarded:
        return direct_ip

    # Walk from rightmost (proxy-appended) to leftmost and pick first untrusted valid IP
    hops = [part.strip() for part in forwarded.split(",") if part.strip()]
    for hop in reversed(hops):
        if _is_valid_ip(hop) and not _ip_matches_trusted(hop, trusted_proxies):
            return hop

    return direct_ip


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
