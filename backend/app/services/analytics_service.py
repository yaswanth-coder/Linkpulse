"""Analytics aggregation and CSV export service."""

import csv
import io
import uuid
from datetime import datetime, timedelta, timezone
from typing import Iterator, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.user import User
from app.repositories.click_repository import ClickRepository
from app.repositories.url_repository import UrlRepository
from app.schemas.analytics import (
    BreakdownItem,
    CampaignAnalyticsItem,
    CityBreakdownItem,
    DailyClicksItem,
    DashboardOverviewResponse,
    HourlyClicksItem,
    LinkAnalyticsSummary,
    TopLinkItem,
)
from app.services.url_service import UrlService, build_short_url_string, to_url_response


def resolve_date_window(
    period: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
) -> Tuple[Optional[datetime], Optional[datetime]]:
    """Resolve preset period ('24h', '7d', '30d', '90d') or explicit bounds into UTC datetimes."""
    now = datetime.now(timezone.utc)
    if start_date is not None or end_date is not None:
        s = start_date.replace(tzinfo=timezone.utc) if start_date and start_date.tzinfo is None else start_date
        e = end_date.replace(tzinfo=timezone.utc) if end_date and end_date.tzinfo is None else end_date
        if s and e and s > e:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="start_date must be earlier than end_date.",
            )
        return s, e

    presets = {
        "24h": timedelta(hours=24),
        "7d": timedelta(days=7),
        "30d": timedelta(days=30),
        "90d": timedelta(days=90),
    }
    if period and period in presets:
        return now - presets[period], now
    return None, None


def _to_breakdown(rows: List[Tuple[str, int]], total: int) -> List[BreakdownItem]:
    if total <= 0:
        return [BreakdownItem(name=name, clicks=count, percentage=0.0) for name, count in rows]
    return [
        BreakdownItem(name=name, clicks=count, percentage=round((count / total) * 100, 2))
        for name, count in rows
    ]


def _to_city_breakdown(rows: List[Tuple[str, str, int]], total: int) -> List[CityBreakdownItem]:
    return [
        CityBreakdownItem(
            country=country,
            city=city,
            clicks=count,
            percentage=round((count / total) * 100, 2) if total > 0 else 0.0,
        )
        for country, city, count in rows
    ]


def _csv_safe(value: object) -> str:
    """Prevent CSV formula injection in spreadsheet tools."""
    text = "" if value is None else str(value)
    if text.startswith(("=", "+", "-", "@")):
        return f"'{text}"
    return text


class AnalyticsService:
    """Service layer for link-level and account-level analytics."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.url_service = UrlService(db)
        self.url_repo = UrlRepository(db)
        self.click_repo = ClickRepository(db)

    def get_link_summary(
        self,
        url_id: uuid.UUID,
        current_user: User,
        period: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> LinkAnalyticsSummary:
        short_url = self.url_service.get_owned_url(url_id, current_user)
        start_at, end_at = resolve_date_window(period, start_date, end_date)
        url_ids = [short_url.id]

        total, human, bots, unique_visitors = self.click_repo.get_summary_counts(url_ids, start_at, end_at)
        daily_rows = self.click_repo.get_daily_clicks(url_ids, start_at, end_at)
        hourly_map = self.click_repo.get_hourly_clicks(url_ids, start_at, end_at)

        devices_raw = self.click_repo.get_dimension_breakdown(url_ids, "device_type", start_at, end_at)
        browsers_raw = self.click_repo.get_dimension_breakdown(url_ids, "browser", start_at, end_at)
        os_raw = self.click_repo.get_dimension_breakdown(url_ids, "operating_system", start_at, end_at)
        referrers_raw = self.click_repo.get_dimension_breakdown(url_ids, "referrer", start_at, end_at)
        countries_raw = self.click_repo.get_dimension_breakdown(url_ids, "country", start_at, end_at)
        cities_raw = self.click_repo.get_city_breakdown(url_ids, start_at, end_at)

        return LinkAnalyticsSummary(
            url=to_url_response(short_url),
            total_clicks=total,
            human_clicks=human,
            bot_clicks=bots,
            estimated_unique_visitors=unique_visitors,
            daily=[
                DailyClicksItem(date=d, clicks=c, human_clicks=h, unique_visitors=u)
                for d, c, h, u in daily_rows
            ],
            hourly=[HourlyClicksItem(hour=h, clicks=hourly_map.get(h, 0)) for h in range(24)],
            devices=_to_breakdown(devices_raw, total),
            browsers=_to_breakdown(browsers_raw, total),
            operating_systems=_to_breakdown(os_raw, total),
            referrers=_to_breakdown(referrers_raw, total),
            countries=_to_breakdown(countries_raw, total),
            cities=_to_city_breakdown(cities_raw, total),
        )

    def get_daily(
        self,
        url_id: uuid.UUID,
        current_user: User,
        period: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> List[DailyClicksItem]:
        short_url = self.url_service.get_owned_url(url_id, current_user)
        start_at, end_at = resolve_date_window(period, start_date, end_date)
        rows = self.click_repo.get_daily_clicks([short_url.id], start_at, end_at)
        return [DailyClicksItem(date=d, clicks=c, human_clicks=h, unique_visitors=u) for d, c, h, u in rows]

    def get_hourly(
        self,
        url_id: uuid.UUID,
        current_user: User,
        period: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> List[HourlyClicksItem]:
        short_url = self.url_service.get_owned_url(url_id, current_user)
        start_at, end_at = resolve_date_window(period, start_date, end_date)
        hourly_map = self.click_repo.get_hourly_clicks([short_url.id], start_at, end_at)
        return [HourlyClicksItem(hour=h, clicks=hourly_map.get(h, 0)) for h in range(24)]

    def get_breakdown(
        self,
        url_id: uuid.UUID,
        current_user: User,
        dimension: str,
        period: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> List[BreakdownItem]:
        short_url = self.url_service.get_owned_url(url_id, current_user)
        start_at, end_at = resolve_date_window(period, start_date, end_date)
        total, _, _, _ = self.click_repo.get_summary_counts([short_url.id], start_at, end_at)
        rows = self.click_repo.get_dimension_breakdown([short_url.id], dimension, start_at, end_at)
        return _to_breakdown(rows, total)

    def get_cities(
        self,
        url_id: uuid.UUID,
        current_user: User,
        period: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> List[CityBreakdownItem]:
        short_url = self.url_service.get_owned_url(url_id, current_user)
        start_at, end_at = resolve_date_window(period, start_date, end_date)
        total, _, _, _ = self.click_repo.get_summary_counts([short_url.id], start_at, end_at)
        rows = self.click_repo.get_city_breakdown([short_url.id], start_at, end_at)
        return _to_city_breakdown(rows, total)

    def export_csv(
        self,
        url_id: uuid.UUID,
        current_user: User,
        period: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> Tuple[Iterator[str], str]:
        short_url = self.url_service.get_owned_url(url_id, current_user)
        start_at, end_at = resolve_date_window(period, start_date, end_date)
        filename = f"linkpulse-{short_url.short_code}-analytics.csv"

        def _row_stream() -> Iterator[str]:
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow(
                [
                    "clicked_at",
                    "country",
                    "city",
                    "device_type",
                    "browser",
                    "operating_system",
                    "referrer",
                    "is_bot",
                    "utm_source",
                    "utm_medium",
                    "utm_campaign",
                ]
            )
            yield buf.getvalue()
            buf.seek(0)
            buf.truncate(0)

            for ev in self.click_repo.iter_clicks_for_export(short_url.id, start_at, end_at):
                clicked_utc = (
                    ev.clicked_at.replace(tzinfo=timezone.utc)
                    if ev.clicked_at.tzinfo is None
                    else ev.clicked_at.astimezone(timezone.utc)
                )
                writer.writerow(
                    [
                        _csv_safe(clicked_utc.isoformat()),
                        _csv_safe(ev.country),
                        _csv_safe(ev.city),
                        _csv_safe(ev.device_type),
                        _csv_safe(ev.browser),
                        _csv_safe(ev.operating_system),
                        _csv_safe(ev.referrer),
                        _csv_safe(ev.is_bot),
                        _csv_safe(ev.utm_source or ""),
                        _csv_safe(ev.utm_medium or ""),
                        _csv_safe(ev.utm_campaign or ""),
                    ]
                )
                yield buf.getvalue()
                buf.seek(0)
                buf.truncate(0)

        return _row_stream(), filename

    def get_dashboard_overview(
        self, current_user: User, period: Optional[str] = "30d"
    ) -> DashboardOverviewResponse:
        recent, total_links = self.url_repo.list_user_urls(
            user_id=current_user.id, sort_by="created_at", sort_order="desc", page=1, page_size=5
        )
        _, active_links = self.url_repo.list_user_urls(
            user_id=current_user.id, status="active", page=1, page_size=1
        )
        top_link_rows, _ = self.url_repo.list_user_urls(
            user_id=current_user.id, sort_by="click_count", sort_order="desc", page=1, page_size=5
        )

        total_clicks, _, _, unique_visitors = self.click_repo.get_summary_counts(user_id=current_user.id)
        start_at, end_at = resolve_date_window(period=period)
        daily_rows = self.click_repo.get_daily_clicks(
            user_id=current_user.id, start_at=start_at, end_at=end_at
        )
        window_total, _, _, _ = self.click_repo.get_summary_counts(
            user_id=current_user.id, start_at=start_at, end_at=end_at
        )
        devices_raw = self.click_repo.get_dimension_breakdown(
            None, "device_type", start_at, end_at, user_id=current_user.id
        )
        referrers_raw = self.click_repo.get_dimension_breakdown(
            None, "referrer", start_at, end_at, user_id=current_user.id
        )
        countries_raw = self.click_repo.get_dimension_breakdown(
            None, "country", start_at, end_at, user_id=current_user.id
        )
        cities_raw = self.click_repo.get_city_breakdown(
            None, start_at, end_at, user_id=current_user.id
        )

        top_links = [
            TopLinkItem(
                id=link.id,
                short_code=link.short_code,
                short_url=build_short_url_string(link.short_code),
                title=link.title,
                original_url=link.original_url,
                click_count=link.click_count,
                is_active=link.is_active,
            )
            for link in top_link_rows
        ]

        return DashboardOverviewResponse(
            total_links=total_links,
            active_links=active_links,
            total_clicks=total_clicks,
            estimated_unique_visitors=unique_visitors,
            recent_links=[to_url_response(item) for item in recent],
            top_links=top_links,
            clicks_over_time=[
                DailyClicksItem(date=d, clicks=c, human_clicks=h, unique_visitors=u)
                for d, c, h, u in daily_rows
            ],
            devices=_to_breakdown(devices_raw, window_total),
            referrers=_to_breakdown(referrers_raw, window_total),
            countries=_to_breakdown(countries_raw, window_total),
            cities=_to_city_breakdown(cities_raw, window_total),
        )

    def get_campaigns(self, current_user: User) -> List[CampaignAnalyticsItem]:
        rows = self.click_repo.get_campaign_analytics(current_user.id)
        return [
            CampaignAnalyticsItem(
                utm_source=r[0],
                utm_medium=r[1],
                utm_campaign=r[2],
                link_count=r[3],
                total_clicks=r[4],
                estimated_unique_visitors=r[5],
            )
            for r in rows
        ]
