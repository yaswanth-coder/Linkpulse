"""Analytics response Pydantic schemas."""

import uuid
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field

from app.schemas.url import UrlResponse


class BreakdownItem(BaseModel):
    name: str
    clicks: int
    percentage: float


class CityBreakdownItem(BaseModel):
    country: str
    city: str
    clicks: int
    percentage: float


class DailyClicksItem(BaseModel):
    date: str
    clicks: int
    human_clicks: int
    unique_visitors: int


class HourlyClicksItem(BaseModel):
    hour: int
    clicks: int


class LinkAnalyticsSummary(BaseModel):
    url: UrlResponse
    total_clicks: int
    human_clicks: int
    bot_clicks: int
    estimated_unique_visitors: int
    daily: List[DailyClicksItem]
    hourly: List[HourlyClicksItem]
    devices: List[BreakdownItem]
    browsers: List[BreakdownItem]
    operating_systems: List[BreakdownItem]
    referrers: List[BreakdownItem]
    countries: List[BreakdownItem]
    cities: List[CityBreakdownItem]


class TopLinkItem(BaseModel):
    id: uuid.UUID
    short_code: str
    short_url: str
    title: Optional[str] = None
    original_url: str
    click_count: int
    is_active: bool


class DashboardOverviewResponse(BaseModel):
    total_links: int
    active_links: int
    total_clicks: int
    estimated_unique_visitors: int
    recent_links: List[UrlResponse]
    top_links: List[TopLinkItem]
    clicks_over_time: List[DailyClicksItem]
    devices: List[BreakdownItem]
    referrers: List[BreakdownItem]
    countries: List[BreakdownItem] = Field(default_factory=list)
    cities: List[CityBreakdownItem] = Field(default_factory=list)


class CampaignAnalyticsItem(BaseModel):
    utm_source: Optional[str] = None
    utm_medium: Optional[str] = None
    utm_campaign: Optional[str] = None
    link_count: int
    total_clicks: int
    estimated_unique_visitors: int


class AdminPlatformStatsResponse(BaseModel):
    total_users: int
    active_users: int
    total_links: int
    active_links: int
    total_clicks: int
    pending_reports: int
    recent_reports_count: int
    generated_at: datetime
