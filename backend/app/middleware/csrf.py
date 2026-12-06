"""CSRF protection middleware validating Origin, Referer, and Sec-Fetch-Site for cookie requests."""

from urllib.parse import urlparse

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import get_settings

_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


def _extract_origin_from_referer(referer: str) -> str:
    parsed = urlparse(referer.strip())
    if not parsed.scheme or not parsed.netloc:
        return ""
    return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}"


class CsrfProtectionMiddleware(BaseHTTPMiddleware):
    """Block cross-site state-changing requests authenticated by cookies."""

    async def dispatch(self, request: Request, call_next):
        if request.method.upper() in _SAFE_METHODS:
            return await call_next(request)

        # Token/API-key clients are not vulnerable to ambient browser cookie CSRF
        auth_header = request.headers.get("authorization", "")
        if auth_header.lower().startswith("bearer ") or request.headers.get("x-api-key"):
            return await call_next(request)

        has_auth_cookie = bool(
            request.cookies.get("access_token") or request.cookies.get("refresh_token")
        )
        is_form_verify = request.url.path.endswith("/verify") and not request.url.path.startswith("/api/")

        if not has_auth_cookie and not is_form_verify:
            return await call_next(request)

        sec_fetch_site = (request.headers.get("sec-fetch-site") or "").lower()
        if sec_fetch_site == "cross-site":
            return JSONResponse(
                status_code=403,
                content={"detail": "Cross-site request blocked by CSRF protection."},
            )

        settings = get_settings()
        allowed_origins = {o.rstrip("/").lower() for o in settings.cors_origins_list}
        allowed_origins.add(settings.SHORT_DOMAIN.rstrip("/").lower())
        allowed_origins.add(settings.FRONTEND_URL.rstrip("/").lower())

        origin = (request.headers.get("origin") or "").strip().rstrip("/").lower()
        referer = request.headers.get("referer") or ""

        if origin:
            if origin not in allowed_origins:
                return JSONResponse(
                    status_code=403,
                    content={"detail": "Untrusted Origin blocked by CSRF protection."},
                )
        elif referer:
            ref_origin = _extract_origin_from_referer(referer)
            if not ref_origin or ref_origin not in allowed_origins:
                return JSONResponse(
                    status_code=403,
                    content={"detail": "Untrusted Referer blocked by CSRF protection."},
                )
        elif settings.APP_ENV.lower() == "production" and has_auth_cookie:
            return JSONResponse(
                status_code=403,
                content={"detail": "Origin or Referer header required for cookie-authenticated requests."},
            )

        return await call_next(request)
