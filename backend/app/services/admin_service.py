"""Administrator moderation, user management, and platform statistics service."""

import uuid
from datetime import datetime, timezone
from typing import List

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.short_url import AbuseReport
from app.models.user import User
from app.repositories.click_repository import ClickRepository
from app.repositories.url_repository import UrlRepository
from app.repositories.user_repository import UserRepository
from app.schemas.analytics import AdminPlatformStatsResponse
from app.schemas.auth import UserResponse
from app.schemas.url import AbuseReportResponse, UrlResponse
from app.services.cache_service import cache_service
from app.services.url_service import to_url_response


def _to_abuse_report_response(report: AbuseReport) -> AbuseReportResponse:
    url = report.short_url
    return AbuseReportResponse(
        id=report.id,
        short_url_id=report.short_url_id,
        short_code=url.short_code if url else None,
        original_url=url.original_url if url else None,
        reason=report.reason,
        reporter_email=report.reporter_email,
        status=report.status,
        created_at=report.created_at,
    )


class AdminService:
    """Service layer for administrative platform stats, abuse moderation, and user control."""

    def __init__(self, db: Session) -> None:
        self.user_repo = UserRepository(db)
        self.url_repo = UrlRepository(db)
        self.click_repo = ClickRepository(db)

    def get_platform_stats(self) -> AdminPlatformStatsResponse:
        total_users, active_users = self.user_repo.count_users()
        total_links, active_links = self.url_repo.count_platform_links()
        total_clicks = self.click_repo.count_all_platform_clicks()
        total_reports, pending_reports = self.url_repo.count_reports()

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

    def list_abuse_reports(self, limit: int = 50, offset: int = 0) -> List[AbuseReportResponse]:
        reports = self.url_repo.list_abuse_reports(limit=limit, offset=offset)
        return [_to_abuse_report_response(report) for report in reports]

    def disable_url(self, url_id: uuid.UUID) -> UrlResponse:
        short_url = self.url_repo.get_by_id(url_id)
        if short_url is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Short URL not found.")
        short_url.is_active = False
        updated = self.url_repo.update(short_url)
        cache_service.invalidate_url(updated.short_code)
        return to_url_response(updated)

    def resolve_report(self, report_id: uuid.UUID, disable_link: bool = True) -> AbuseReportResponse:
        report = self.url_repo.get_abuse_report(report_id)
        if report is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
        if disable_link and report.short_url is not None:
            report.short_url.is_active = False
            self.url_repo.update(report.short_url)
            cache_service.invalidate_url(report.short_url.short_code)
        report.status = "resolved"
        updated = self.url_repo.update_abuse_report(report)
        return _to_abuse_report_response(updated)

    def list_users(self, limit: int = 50, offset: int = 0) -> List[UserResponse]:
        users = self.user_repo.list_users(limit=limit, offset=offset)
        return [UserResponse.model_validate(u) for u in users]

    def toggle_user_status(self, user_id: uuid.UUID, admin_user: User) -> UserResponse:
        target = self.user_repo.get_by_id(user_id)
        if target is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
        if target.id == admin_user.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Administrators cannot deactivate their own account.",
            )
        target.is_active = not target.is_active
        updated = self.user_repo.update(target)
        return UserResponse.model_validate(updated)
