"""FastAPI application entrypoint for LinkPulse."""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.middleware.csrf import CsrfProtectionMiddleware
from app.middleware.error_handler import register_exception_handlers
from app.middleware.rate_limit import RateLimitMiddleware
from app.middleware.security_headers import SecurityHeadersMiddleware
from app.routers import admin, analytics, auth, health, redirect, urls

_settings = get_settings()
logging.basicConfig(
    level=getattr(logging, _settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)


def create_app() -> FastAPI:
    """Create and configure the LinkPulse FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title="LinkPulse API",
        description="URL Shortener and Link Analytics SaaS API",
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-API-Key"],
    )
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(CsrfProtectionMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    register_exception_handlers(app)

    # Register API and health routes before the catch-all /{short_code} redirect router
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(urls.router)
    app.include_router(analytics.router)
    app.include_router(admin.router)
    app.include_router(redirect.router)

    return app


app = create_app()
