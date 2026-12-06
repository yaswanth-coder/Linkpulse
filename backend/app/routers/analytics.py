"""Link analytics and CSV export API routes."""

import uuid
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.schemas.analytics import (
    BreakdownItem,
    CityBreakdownItem,
    DailyClicksItem,
    HourlyClicksItem,
    LinkAnalyticsSummary,
)
from app.services.analytics_service import AnalyticsService

router = APIRouter(prefix="/api/v1/urls/{url_id}/analytics", tags=["Analytics"])


@router.get("", response_model=LinkAnalyticsSummary)
def get_analytics_summary(
    url_id: uuid.UUID,
    period: Optional[str] = Query(default=None, pattern="^(24h|7d|30d|90d)$"),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return full analytics summary for an owned short URL."""
    service = AnalyticsService(db)
    return service.get_link_summary(url_id, current_user, period, start_date, end_date)


@router.get("/daily", response_model=List[DailyClicksItem])
def get_daily_analytics(
    url_id: uuid.UUID,
    period: Optional[str] = Query(default=None, pattern="^(24h|7d|30d|90d)$"),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return daily click counts for an owned short URL."""
    service = AnalyticsService(db)
    return service.get_daily(url_id, current_user, period, start_date, end_date)


@router.get("/hourly", response_model=List[HourlyClicksItem])
def get_hourly_analytics(
    url_id: uuid.UUID,
    period: Optional[str] = Query(default=None, pattern="^(24h|7d|30d|90d)$"),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return hourly click distribution (0-23 UTC) for an owned short URL."""
    service = AnalyticsService(db)
    return service.get_hourly(url_id, current_user, period, start_date, end_date)


@router.get("/devices", response_model=List[BreakdownItem])
def get_device_analytics(
    url_id: uuid.UUID,
    period: Optional[str] = Query(default=None, pattern="^(24h|7d|30d|90d)$"),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return device type breakdown for an owned short URL."""
    service = AnalyticsService(db)
    return service.get_breakdown(url_id, current_user, "device_type", period, start_date, end_date)


@router.get("/browsers", response_model=List[BreakdownItem])
def get_browser_analytics(
    url_id: uuid.UUID,
    period: Optional[str] = Query(default=None, pattern="^(24h|7d|30d|90d)$"),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return browser breakdown for an owned short URL."""
    service = AnalyticsService(db)
    return service.get_breakdown(url_id, current_user, "browser", period, start_date, end_date)


@router.get("/os", response_model=List[BreakdownItem])
def get_os_analytics(
    url_id: uuid.UUID,
    period: Optional[str] = Query(default=None, pattern="^(24h|7d|30d|90d)$"),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return operating system breakdown for an owned short URL."""
    service = AnalyticsService(db)
    return service.get_breakdown(url_id, current_user, "operating_system", period, start_date, end_date)


@router.get("/referrers", response_model=List[BreakdownItem])
def get_referrer_analytics(
    url_id: uuid.UUID,
    period: Optional[str] = Query(default=None, pattern="^(24h|7d|30d|90d)$"),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return referrer traffic breakdown for an owned short URL."""
    service = AnalyticsService(db)
    return service.get_breakdown(url_id, current_user, "referrer", period, start_date, end_date)


@router.get("/countries", response_model=List[BreakdownItem])
def get_country_analytics(
    url_id: uuid.UUID,
    period: Optional[str] = Query(default=None, pattern="^(24h|7d|30d|90d)$"),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return country breakdown for an owned short URL."""
    service = AnalyticsService(db)
    return service.get_breakdown(url_id, current_user, "country", period, start_date, end_date)


@router.get("/cities", response_model=List[CityBreakdownItem])
def get_city_analytics(
    url_id: uuid.UUID,
    period: Optional[str] = Query(default=None, pattern="^(24h|7d|30d|90d)$"),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return city breakdown for an owned short URL."""
    service = AnalyticsService(db)
    return service.get_cities(url_id, current_user, period, start_date, end_date)


@router.get("/export")
def export_analytics_csv(
    url_id: uuid.UUID,
    period: Optional[str] = Query(default=None, pattern="^(24h|7d|30d|90d)$"),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Stream click events for an owned short URL as a CSV download."""
    service = AnalyticsService(db)
    csv_stream, filename = service.export_csv(url_id, current_user, period, start_date, end_date)
    return StreamingResponse(
        content=csv_stream,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
