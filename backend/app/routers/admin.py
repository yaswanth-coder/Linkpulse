"""Administrator moderation, user management, and platform statistics routes."""

import uuid
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_admin
from app.models.user import User
from app.repositories.click_repository import ClickRepository
from app.repositories.url_repository import UrlRepository
from app.repositories.user_repository import UserRepository
from app.schemas.analytics import AdminPlatformStatsResponse
from app.schemas.auth import UserResponse
from app.schemas.url import AbuseReportResponse, UrlResponse
from app.services.cache_service import cache_service
from app.services.url_service import to_url_response

router = APIRouter(prefix="/api/v1/admin", tags=["Admin"])


@router.get("/stats", response_model=AdminPlatformStatsResponse)
def get_platform_stats(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Return platform-wide operational metrics for administrators."""
    user_repo = UserRepository(db)
    url_repo = UrlRepository(db)
    click_repo = ClickRepository(db)

    total_users, active_users = user_repo.count_users()
    total_links, active_links = url_repo.count_platform_links()
    total_clicks = click_repo.count_all_platform_clicks()
    total_reports, pending_reports = url_repo.count_reports()

    return AdminPlatformStatsResponse(
        total_users=total_users,
        active_users=active_users,
        total_links=total_links,
        active_links=active_links,
        total_clicks=total_clicks,
        pending_reports=pending_reports,
        recent_reports_count=total_reports,
        generated_at=datetime.now(timezone.utc),
    )


@router.get("/reports", response_model=List[AbuseReportResponse])
def list_abuse_reports(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """List reported links for administrative review."""
    url_repo = UrlRepository(db)
    reports = url_repo.list_abuse_reports()
    results: List[AbuseReportResponse] = []
    for report in reports:
        url = url_repo.get_by_id(report.short_url_id)
        results.append(
            AbuseReportResponse(
                id=report.id,
                short_url_id=report.short_url_id,
                short_code=url.short_code if url else None,
                original_url=url.original_url if url else None,
                reason=report.reason,
                reporter_email=report.reporter_email,
                status=report.status,
                created_at=report.created_at,
            )
        )
    return results


@router.post("/urls/{url_id}/disable", response_model=UrlResponse)
def admin_disable_url(
    url_id: uuid.UUID,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Disable an abusive short URL and invalidate its cache entry."""
    url_repo = UrlRepository(db)
    short_url = url_repo.get_by_id(url_id)
    if short_url is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Short URL not found.")
    short_url.is_active = False
    updated = url_repo.update(short_url)
    cache_service.invalidate_url(updated.short_code)
    return to_url_response(updated)


@router.post("/reports/{report_id}/resolve", response_model=AbuseReportResponse)
def resolve_report(
    report_id: uuid.UUID,
    disable_link: bool = True,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Mark an abuse report as resolved and optionally disable the reported link."""
    url_repo = UrlRepository(db)
    report = url_repo.get_abuse_report(report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
    if disable_link:
        url = url_repo.get_by_id(report.short_url_id)
        if url is not None:
            url.is_active = False
            url_repo.update(url)
            cache_service.invalidate_url(url.short_code)
    report.status = "resolved"
    updated = url_repo.update_abuse_report(report)
    url = url_repo.get_by_id(updated.short_url_id)
    return AbuseReportResponse(
        id=updated.id,
        short_url_id=updated.short_url_id,
        short_code=url.short_code if url else None,
        original_url=url.original_url if url else None,
        reason=updated.reason,
        reporter_email=updated.reporter_email,
        status=updated.status,
        created_at=updated.created_at,
    )


@router.get("/users", response_model=List[UserResponse])
def list_users(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """List registered users for administration."""
    user_repo = UserRepository(db)
    return [UserResponse.model_validate(u) for u in user_repo.list_users()]


@router.post("/users/{user_id}/toggle", response_model=UserResponse)
def toggle_user_status(
    user_id: uuid.UUID,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Enable or disable a non-admin user account."""
    user_repo = UserRepository(db)
    target = user_repo.get_by_id(user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if target.id == admin_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot deactivate their own account.",
        )
    target.is_active = not target.is_active
    updated = user_repo.update(target)
    return UserResponse.model_validate(updated)
