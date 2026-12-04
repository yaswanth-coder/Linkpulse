"""Short URL creation, management, dashboard overview, QR code, and abuse reporting routes."""

import uuid
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user, get_optional_current_user
from app.models.user import User
from app.schemas.analytics import CampaignAnalyticsItem, DashboardOverviewResponse
from app.schemas.url import (
    AbuseReportCreateRequest,
    AbuseReportResponse,
    PaginatedUrlsResponse,
    QrCodeRequest,
    QrCodeResponse,
    UrlCreateRequest,
    UrlResponse,
    UrlUpdateRequest,
)
from app.services.analytics_service import AnalyticsService
from app.services.qr_service import generate_qr_code
from app.services.url_service import UrlService, build_short_url_string, to_url_response

router = APIRouter(prefix="/api/v1", tags=["URLs"])


@router.post("/urls", response_model=UrlResponse, status_code=status.HTTP_201_CREATED)
def create_short_url(
    payload: UrlCreateRequest,
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
):
    """Create a short URL (supports authenticated users and guest shortening)."""
    service = UrlService(db)
    return service.create_short_url(payload, current_user)


@router.get("/urls", response_model=PaginatedUrlsResponse)
def list_urls(
    search: Optional[str] = Query(default=None, max_length=120),
    status_filter: Optional[str] = Query(default=None, alias="status", pattern="^(active|disabled|expired)$"),
    created_from: Optional[datetime] = Query(default=None),
    created_to: Optional[datetime] = Query(default=None),
    sort_by: str = Query(default="created_at", pattern="^(created_at|click_count|title|short_code|expires_at)$"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List paginated short URLs owned by the authenticated user."""
    service = UrlService(db)
    return service.list_user_urls(
        current_user=current_user,
        search=search,
        status_filter=status_filter,
        created_from=created_from,
        created_to=created_to,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@router.get("/urls/dashboard", response_model=DashboardOverviewResponse)
def get_dashboard_overview(
    period: Optional[str] = Query(default="30d", pattern="^(24h|7d|30d|90d)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return aggregated dashboard overview metrics across the current user's links."""
    service = AnalyticsService(db)
    return service.get_dashboard_overview(current_user, period=period)


@router.get("/urls/campaigns", response_model=List[CampaignAnalyticsItem])
def get_campaign_analytics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return grouped UTM campaign analytics for the current user's links."""
    service = AnalyticsService(db)
    return service.get_campaigns(current_user)


@router.get("/urls/{url_id}", response_model=UrlResponse)
def get_url(
    url_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get a single short URL owned by the current user."""
    service = UrlService(db)
    return to_url_response(service.get_owned_url(url_id, current_user))


@router.patch("/urls/{url_id}", response_model=UrlResponse)
def update_url(
    url_id: uuid.UUID,
    payload: UrlUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update short URL properties and invalidate cache."""
    service = UrlService(db)
    return service.update_url(url_id, payload, current_user)


@router.delete("/urls/{url_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_url(
    url_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a short URL owned by the current user."""
    service = UrlService(db)
    service.delete_url(url_id, current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/urls/{url_id}/disable", response_model=UrlResponse)
def disable_url(
    url_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Disable an active short URL and invalidate cache."""
    service = UrlService(db)
    return service.set_active_status(url_id, False, current_user)


@router.post("/urls/{url_id}/enable", response_model=UrlResponse)
def enable_url(
    url_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Enable a disabled short URL and invalidate cache."""
    service = UrlService(db)
    return service.set_active_status(url_id, True, current_user)


@router.post("/urls/{url_id}/qr", response_model=QrCodeResponse)
def generate_url_qr(
    url_id: uuid.UUID,
    payload: Optional[QrCodeRequest] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Generate a PNG or SVG QR code containing the actual short URL."""
    req = payload or QrCodeRequest()
    service = UrlService(db)
    record = service.get_owned_url(url_id, current_user)
    full_short_url = build_short_url_string(record.short_code)
    content_type, data = generate_qr_code(full_short_url, fmt=req.format, size=req.size)
    return QrCodeResponse(
        short_url=full_short_url,
        format=req.format,
        content_type=content_type,
        data=data,
    )


@router.post("/urls/{url_id}/report", response_model=AbuseReportResponse, status_code=status.HTTP_201_CREATED)
def report_url_abuse(
    url_id: uuid.UUID,
    payload: AbuseReportCreateRequest,
    db: Session = Depends(get_db),
):
    """Submit an abuse report for a short URL by ID."""
    service = UrlService(db)
    report = service.report_abuse(payload, url_id=url_id)
    return AbuseReportResponse.model_validate(report)


@router.post("/reports", response_model=AbuseReportResponse, status_code=status.HTTP_201_CREATED)
def report_abuse_by_code(
    payload: AbuseReportCreateRequest,
    db: Session = Depends(get_db),
):
    """Submit an abuse report by short_code."""
    service = UrlService(db)
    report = service.report_abuse(payload)
    return AbuseReportResponse.model_validate(report)
