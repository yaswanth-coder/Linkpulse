"""Administrator moderation, user management, and platform statistics routes."""

import uuid
from typing import List

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_admin
from app.models.user import User
from app.schemas.analytics import AdminPlatformStatsResponse
from app.schemas.auth import UserResponse
from app.schemas.url import AbuseReportResponse, UrlResponse
from app.services.admin_service import AdminService

router = APIRouter(prefix="/api/v1/admin", tags=["Admin"])


@router.get("/stats", response_model=AdminPlatformStatsResponse)
def get_platform_stats(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Return platform-wide operational metrics for administrators."""
    return AdminService(db).get_platform_stats()


@router.get("/reports", response_model=List[AbuseReportResponse])
def list_abuse_reports(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """List reported links for administrative review."""
    return AdminService(db).list_abuse_reports(limit=limit, offset=offset)


@router.post("/urls/{url_id}/disable", response_model=UrlResponse)
def admin_disable_url(
    url_id: uuid.UUID,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Disable an abusive short URL and invalidate its cache entry."""
    return AdminService(db).disable_url(url_id)


@router.post("/reports/{report_id}/resolve", response_model=AbuseReportResponse)
def resolve_report(
    report_id: uuid.UUID,
    disable_link: bool = True,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Mark an abuse report as resolved and optionally disable the reported link."""
    return AdminService(db).resolve_report(report_id, disable_link=disable_link)


@router.get("/users", response_model=List[UserResponse])
def list_users(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """List registered users for administration."""
    return AdminService(db).list_users(limit=limit, offset=offset)


@router.post("/users/{user_id}/toggle", response_model=UserResponse)
def toggle_user_status(
    user_id: uuid.UUID,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Enable or disable a non-admin user account."""
    return AdminService(db).toggle_user_status(user_id, admin_user)
