"""Short URL business logic service."""

import math
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.short_url import AbuseReport, ShortUrl
from app.models.user import User
from app.repositories.url_repository import UrlRepository
from app.schemas.url import (
    AbuseReportCreateRequest,
    PaginatedUrlsResponse,
    QrCodeRequest,
    QrCodeResponse,
    UrlCreateRequest,
    UrlResponse,
    UrlUpdateRequest,
)
from app.services import shortcode_service
from app.services.cache_service import cache_service
from app.services.qr_service import generate_qr_code
from app.utils.security import hash_password
from app.utils.url_validator import (
    UrlValidationError,
    validate_custom_alias,
    validate_destination_url,
)

MAX_CODE_GENERATION_ATTEMPTS = 5


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def is_url_expired(expires_at: Optional[datetime]) -> bool:
    """Return True if expires_at is in the past in UTC."""
    normalized = _ensure_utc(expires_at)
    if normalized is None:
        return False
    return normalized <= datetime.now(timezone.utc)


def build_short_url_string(short_code: str) -> str:
    """Build full public short URL from configured SHORT_DOMAIN."""
    domain = get_settings().SHORT_DOMAIN.rstrip("/")
    return f"{domain}/{short_code}"


def to_url_response(model: ShortUrl) -> UrlResponse:
    """Convert ShortUrl ORM model into public UrlResponse schema."""
    return UrlResponse(
        id=model.id,
        user_id=model.user_id,
        original_url=model.original_url,
        short_code=model.short_code,
        short_url=build_short_url_string(model.short_code),
        is_custom_alias=model.is_custom_alias,
        title=model.title,
        created_at=model.created_at,
        updated_at=model.updated_at,
        expires_at=model.expires_at,
        is_active=model.is_active,
        is_expired=is_url_expired(model.expires_at),
        has_password=bool(model.password_hash),
        click_count=model.click_count,
        utm_source=model.utm_source,
        utm_medium=model.utm_medium,
        utm_campaign=model.utm_campaign,
        utm_content=model.utm_content,
        utm_term=model.utm_term,
    )


class UrlService:
    """Service layer for creating, managing, and validating short URLs."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = UrlRepository(db)

    def create_short_url(
        self, payload: UrlCreateRequest, current_user: Optional[User] = None
    ) -> UrlResponse:
        settings = get_settings()
        if current_user is None and not settings.ALLOW_GUEST_SHORTENING:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication is required to create short URLs.",
            )

        try:
            normalized_url = validate_destination_url(payload.original_url)
        except UrlValidationError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(exc),
            ) from exc

        expires_at = _ensure_utc(payload.expires_at)
        if expires_at is None and current_user and current_user.default_expiration_days:
            expires_at = datetime.now(timezone.utc) + timedelta(days=current_user.default_expiration_days)

        if expires_at is not None and expires_at <= datetime.now(timezone.utc):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Expiration date must be in the future.",
            )

        password_hash = hash_password(payload.password) if payload.password else None
        title = payload.title.strip() if payload.title else None

        if payload.custom_alias:
            if current_user is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Please sign in to create custom aliases.",
                )
            try:
                alias = validate_custom_alias(payload.custom_alias)
            except UrlValidationError as exc:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=str(exc),
                ) from exc

            if self.repo.exists_short_code(alias):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="This custom alias is already in use.",
                )

            short_url = ShortUrl(
                user_id=current_user.id,
                original_url=normalized_url,
                short_code=alias,
                is_custom_alias=True,
                title=title,
                expires_at=expires_at,
                password_hash=password_hash,
                utm_source=payload.utm_source,
                utm_medium=payload.utm_medium,
                utm_campaign=payload.utm_campaign,
                utm_content=payload.utm_content,
                utm_term=payload.utm_term,
            )
            try:
                created = self.repo.create(short_url)
                return to_url_response(created)
            except IntegrityError as exc:
                self.db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="This custom alias is already in use.",
                ) from exc

        for _ in range(MAX_CODE_GENERATION_ATTEMPTS):
            candidate = shortcode_service.generate_short_code()
            short_url = ShortUrl(
                user_id=current_user.id if current_user else None,
                original_url=normalized_url,
                short_code=candidate,
                is_custom_alias=False,
                title=title,
                expires_at=expires_at,
                password_hash=password_hash,
                utm_source=payload.utm_source,
                utm_medium=payload.utm_medium,
                utm_campaign=payload.utm_campaign,
                utm_content=payload.utm_content,
                utm_term=payload.utm_term,
            )
            try:
                created = self.repo.create(short_url)
                return to_url_response(created)
            except IntegrityError:
                self.db.rollback()
                continue

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate a unique short code. Please try again.",
        )

    def get_owned_url(self, url_id: uuid.UUID, current_user: User) -> ShortUrl:
        short_url = self.repo.get_by_id(url_id)
        if short_url is None or (short_url.user_id != current_user.id and current_user.role != "admin"):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Short URL not found.")
        return short_url

    def list_user_urls(
        self,
        current_user: User,
        search: Optional[str] = None,
        status_filter: Optional[str] = None,
        created_from: Optional[datetime] = None,
        created_to: Optional[datetime] = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
        page: int = 1,
        page_size: int = 10,
    ) -> PaginatedUrlsResponse:
        created_from_utc = _ensure_utc(created_from)
        created_to_utc = _ensure_utc(created_to)
        if created_from_utc and created_to_utc and created_from_utc > created_to_utc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="created_from must be earlier than or equal to created_to.",
            )

        items, total = self.repo.list_user_urls(
            user_id=current_user.id,
            search=search,
            status=status_filter,
            created_from=created_from_utc,
            created_to=created_to_utc,
            sort_by=sort_by,
            sort_order=sort_order,
            page=page,
            page_size=page_size,
        )
        total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
        return PaginatedUrlsResponse(
            items=[to_url_response(item) for item in items],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    def update_url(self, url_id: uuid.UUID, payload: UrlUpdateRequest, current_user: User) -> UrlResponse:
        short_url = self.get_owned_url(url_id, current_user)
        old_code = short_url.short_code

        if payload.original_url is not None:
            try:
                short_url.original_url = validate_destination_url(payload.original_url)
            except UrlValidationError as exc:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=str(exc),
                ) from exc

        if payload.title is not None:
            short_url.title = payload.title.strip() or None

        if payload.custom_alias is not None and payload.custom_alias != short_url.short_code:
            try:
                new_alias = validate_custom_alias(payload.custom_alias)
            except UrlValidationError as exc:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=str(exc),
                ) from exc
            if self.repo.exists_short_code(new_alias):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="This custom alias is already in use.",
                )
            short_url.short_code = new_alias
            short_url.is_custom_alias = True

        if payload.clear_expiration:
            short_url.expires_at = None
        elif payload.expires_at is not None:
            exp = _ensure_utc(payload.expires_at)
            if exp is not None and exp <= datetime.now(timezone.utc):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Expiration date must be in the future.",
                )
            short_url.expires_at = exp

        if payload.clear_password:
            short_url.password_hash = None
        elif payload.password is not None:
            short_url.password_hash = hash_password(payload.password)

        if payload.is_active is not None:
            short_url.is_active = payload.is_active

        for field in ("utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term"):
            val = getattr(payload, field)
            if val is not None:
                setattr(short_url, field, val.strip() or None)

        try:
            updated = self.repo.update(short_url)
        except IntegrityError as exc:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This custom alias is already in use.",
            ) from exc

        cache_service.invalidate_url(old_code)
        if updated.short_code != old_code:
            cache_service.invalidate_url(updated.short_code)
        return to_url_response(updated)

    def set_active_status(self, url_id: uuid.UUID, is_active: bool, current_user: User) -> UrlResponse:
        short_url = self.get_owned_url(url_id, current_user)
        short_url.is_active = is_active
        updated = self.repo.update(short_url)
        cache_service.invalidate_url(updated.short_code)
        return to_url_response(updated)

    def delete_url(self, url_id: uuid.UUID, current_user: User) -> None:
        short_url = self.get_owned_url(url_id, current_user)
        short_code = short_url.short_code
        self.repo.delete(short_url)
        cache_service.invalidate_url(short_code)

    def generate_qr(
        self, url_id: uuid.UUID, current_user: User, payload: Optional[QrCodeRequest] = None
    ) -> QrCodeResponse:
        req = payload or QrCodeRequest()
        record = self.get_owned_url(url_id, current_user)
        full_short_url = build_short_url_string(record.short_code)
        content_type, data = generate_qr_code(full_short_url, fmt=req.format, size=req.size)
        return QrCodeResponse(
            short_url=full_short_url,
            format=req.format,
            content_type=content_type,
            data=data,
        )

    def report_abuse(
        self,
        payload: AbuseReportCreateRequest,
        url_id: Optional[uuid.UUID] = None,
    ) -> AbuseReport:
        short_url: Optional[ShortUrl] = None
        if url_id is not None:
            short_url = self.repo.get_by_id(url_id)
        elif payload.short_code and payload.short_code.strip():
            short_url = self.repo.get_by_short_code(payload.short_code.strip().lstrip("/"))
        else:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="short_code is required to submit an abuse report.",
            )

        if short_url is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target short URL not found.")

        return self.repo.create_abuse_report(
            short_url_id=short_url.id,
            reason=payload.reason,
            reporter_email=payload.reporter_email,
        )
