"""URL redirection service implementing cache-aside lookup and click tracking."""

import logging
import uuid
from datetime import datetime, timezone
from typing import Dict, Optional
from urllib.parse import urlparse

from fastapi import BackgroundTasks, HTTPException, status
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings
from app.database import engine as default_engine
from app.repositories.click_repository import ClickRepository
from app.repositories.url_repository import UrlRepository
from app.services.cache_service import cache_service
from app.utils.geo import lookup_geo
from app.utils.security import compute_visitor_hash, verify_password
from app.utils.url_validator import is_valid_short_code_format
from app.utils.user_agent import parse_user_agent_header

logger = logging.getLogger(__name__)

_KNOWN_REFERRER_DOMAINS = (
    ("google.", "Google"),
    ("instagram.com", "Instagram"),
    ("l.instagram.com", "Instagram"),
    ("facebook.com", "Facebook"),
    ("fb.com", "Facebook"),
    ("fb.me", "Facebook"),
    ("l.facebook.com", "Facebook"),
    ("linkedin.com", "LinkedIn"),
    ("lnkd.in", "LinkedIn"),
    ("whatsapp.com", "WhatsApp"),
    ("wa.me", "WhatsApp"),
)


class LinkPasswordRequiredError(Exception):
    """Raised when a short link requires a password before redirecting."""


class LinkInvalidPasswordError(Exception):
    """Raised when an incorrect password is supplied for a protected link."""


def normalize_referrer(raw_referrer: Optional[str]) -> str:
    """Normalize HTTP Referer header into Google, Instagram, Facebook, LinkedIn, WhatsApp, Direct, or Other."""
    if not raw_referrer or not raw_referrer.strip():
        return "Direct"

    parsed = urlparse(raw_referrer.strip())
    host = (parsed.hostname or "").lower()
    if not host:
        return "Direct"

    for pattern, label in _KNOWN_REFERRER_DOMAINS:
        if pattern in host:
            return label

    return "Other"


def _compute_cache_ttl(expires_at_iso: Optional[str]) -> int:
    default_ttl = get_settings().CACHE_TTL_SECONDS
    if not expires_at_iso:
        return default_ttl
    expires_at = datetime.fromisoformat(expires_at_iso)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    remaining = int((expires_at - datetime.now(timezone.utc)).total_seconds())
    return max(0, min(default_ttl, remaining))


def _persist_click_event(
    db: Session,
    url_id: uuid.UUID,
    client_ip: str,
    user_agent: Optional[str],
    referrer: Optional[str],
    utm_source: Optional[str],
    utm_medium: Optional[str],
    utm_campaign: Optional[str],
    geo_headers: Optional[Dict[str, str]] = None,
) -> None:
    parsed_ua = parse_user_agent_header(user_agent)
    country, city = lookup_geo(client_ip, headers=geo_headers)
    normalized_ref = normalize_referrer(referrer)
    visitor_hash = compute_visitor_hash(client_ip or "unknown", user_agent or "")

    ClickRepository(db).create_click(
        short_url_id=url_id,
        country=country,
        city=city,
        device_type=parsed_ua.device_type,
        browser=parsed_ua.browser,
        operating_system=parsed_ua.operating_system,
        referrer=normalized_ref,
        visitor_hash=visitor_hash,
        is_bot=parsed_ua.is_bot,
        utm_source=utm_source,
        utm_medium=utm_medium,
        utm_campaign=utm_campaign,
    )
    UrlRepository(db).increment_click_count(url_id)


def record_click_background(
    session_bind: Engine,
    url_id: uuid.UUID,
    client_ip: str,
    user_agent: Optional[str],
    referrer: Optional[str],
    utm_source: Optional[str],
    utm_medium: Optional[str],
    utm_campaign: Optional[str],
    geo_headers: Optional[Dict[str, str]] = None,
) -> None:
    """Persist click event and increment click counter in a dedicated short-lived DB session."""
    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=session_bind)
    db = session_factory()
    try:
        _persist_click_event(
            db=db,
            url_id=url_id,
            client_ip=client_ip,
            user_agent=user_agent,
            referrer=referrer,
            utm_source=utm_source,
            utm_medium=utm_medium,
            utm_campaign=utm_campaign,
            geo_headers=geo_headers,
        )
    except Exception:
        logger.exception("Failed to record click event for short_url_id=%s", url_id)
    finally:
        db.close()


class RedirectService:
    """Handles short URL resolution, cache-aside caching, validation, and click recording."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.url_repo = UrlRepository(db)
        self.click_repo = ClickRepository(db)

    def resolve_and_track(
        self,
        short_code: str,
        client_ip: str,
        user_agent: Optional[str],
        referrer: Optional[str],
        provided_password: Optional[str] = None,
        background_tasks: Optional[BackgroundTasks] = None,
        geo_headers: Optional[Dict[str, str]] = None,
    ) -> str:
        if not is_valid_short_code_format(short_code):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Short link not found.")

        cached = cache_service.get_cached_url(short_code)
        url_id: Optional[uuid.UUID] = None
        original_url: Optional[str] = None
        utm_source: Optional[str] = None
        utm_medium: Optional[str] = None
        utm_campaign: Optional[str] = None

        if cached is not None:
            if not cached.get("is_active", True):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="This short link has been disabled.",
                )
            expires_iso = cached.get("expires_at")
            if expires_iso:
                exp = datetime.fromisoformat(expires_iso)
                if exp.tzinfo is None:
                    exp = exp.replace(tzinfo=timezone.utc)
                if exp <= datetime.now(timezone.utc):
                    cache_service.invalidate_url(short_code)
                    raise HTTPException(
                        status_code=status.HTTP_410_GONE,
                        detail="This short link has expired.",
                    )

            if cached.get("has_password"):
                # Always verify password against DB record
                cached = None
            else:
                url_id = uuid.UUID(cached["id"])
                original_url = cached["original_url"]
                utm_source = cached.get("utm_source")
                utm_medium = cached.get("utm_medium")
                utm_campaign = cached.get("utm_campaign")

        if cached is None:
            record = self.url_repo.get_by_short_code(short_code)
            if record is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Short link not found.")
            if not record.is_active:
                cache_service.invalidate_url(short_code)
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="This short link has been disabled.",
                )
            if record.expires_at is not None:
                exp = record.expires_at
                if exp.tzinfo is None:
                    exp = exp.replace(tzinfo=timezone.utc)
                if exp <= datetime.now(timezone.utc):
                    cache_service.invalidate_url(short_code)
                    raise HTTPException(
                        status_code=status.HTTP_410_GONE,
                        detail="This short link has expired.",
                    )

            if record.password_hash:
                if not provided_password:
                    raise LinkPasswordRequiredError("Password is required to access this link.")
                if not verify_password(provided_password, record.password_hash):
                    raise LinkInvalidPasswordError("Incorrect link password.")

            url_id = record.id
            original_url = record.original_url
            utm_source = record.utm_source
            utm_medium = record.utm_medium
            utm_campaign = record.utm_campaign

            expires_iso = record.expires_at.isoformat() if record.expires_at else None
            ttl = _compute_cache_ttl(expires_iso)
            if ttl > 0:
                cache_service.set_cached_url(
                    short_code,
                    {
                        "id": str(record.id),
                        "original_url": record.original_url,
                        "is_active": record.is_active,
                        "expires_at": expires_iso,
                        "has_password": bool(record.password_hash),
                        "utm_source": record.utm_source,
                        "utm_medium": record.utm_medium,
                        "utm_campaign": record.utm_campaign,
                    },
                    ttl_seconds=ttl,
                )

        assert url_id is not None and original_url is not None

        bind = self.db.get_bind() or default_engine
        if background_tasks is not None:
            background_tasks.add_task(
                record_click_background,
                bind,
                url_id,
                client_ip,
                user_agent,
                referrer,
                utm_source,
                utm_medium,
                utm_campaign,
                geo_headers,
            )
        else:
            _persist_click_event(
                db=self.db,
                url_id=url_id,
                client_ip=client_ip,
                user_agent=user_agent,
                referrer=referrer,
                utm_source=utm_source,
                utm_medium=utm_medium,
                utm_campaign=utm_campaign,
                geo_headers=geo_headers,
            )
        return original_url
