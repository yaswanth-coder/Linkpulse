"""Short URL, campaign, and abuse report Pydantic schemas."""

import uuid
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UrlCreateRequest(BaseModel):
    original_url: str = Field(..., min_length=1, max_length=2048)
    title: Optional[str] = Field(default=None, max_length=200)
    custom_alias: Optional[str] = Field(default=None, max_length=64)
    expires_at: Optional[datetime] = None
    password: Optional[str] = Field(default=None, min_length=4, max_length=128)
    utm_source: Optional[str] = Field(default=None, max_length=100)
    utm_medium: Optional[str] = Field(default=None, max_length=100)
    utm_campaign: Optional[str] = Field(default=None, max_length=100)
    utm_content: Optional[str] = Field(default=None, max_length=100)
    utm_term: Optional[str] = Field(default=None, max_length=100)


class UrlUpdateRequest(BaseModel):
    original_url: Optional[str] = Field(default=None, min_length=1, max_length=2048)
    title: Optional[str] = Field(default=None, max_length=200)
    custom_alias: Optional[str] = Field(default=None, max_length=64)
    expires_at: Optional[datetime] = None
    clear_expiration: bool = False
    password: Optional[str] = Field(default=None, min_length=4, max_length=128)
    clear_password: bool = False
    is_active: Optional[bool] = None
    utm_source: Optional[str] = Field(default=None, max_length=100)
    utm_medium: Optional[str] = Field(default=None, max_length=100)
    utm_campaign: Optional[str] = Field(default=None, max_length=100)
    utm_content: Optional[str] = Field(default=None, max_length=100)
    utm_term: Optional[str] = Field(default=None, max_length=100)


class UrlResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: Optional[uuid.UUID] = None
    original_url: str
    short_code: str
    short_url: str
    is_custom_alias: bool
    title: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    expires_at: Optional[datetime] = None
    is_active: bool
    is_expired: bool
    has_password: bool
    click_count: int
    utm_source: Optional[str] = None
    utm_medium: Optional[str] = None
    utm_campaign: Optional[str] = None
    utm_content: Optional[str] = None
    utm_term: Optional[str] = None


class PaginatedUrlsResponse(BaseModel):
    items: List[UrlResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class QrCodeRequest(BaseModel):
    format: str = Field(default="png", pattern="^(png|svg)$")
    size: int = Field(default=256, ge=128, le=1024)


class QrCodeResponse(BaseModel):
    short_url: str
    format: str
    content_type: str
    data: str


class RedirectVerifyRequest(BaseModel):
    password: str = Field(..., min_length=1, max_length=128)


class AbuseReportCreateRequest(BaseModel):
    short_code: Optional[str] = Field(default=None, max_length=64)
    reason: str = Field(..., min_length=5, max_length=1000)
    reporter_email: Optional[EmailStr] = None


class AbuseReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    short_url_id: uuid.UUID
    short_code: Optional[str] = None
    original_url: Optional[str] = None
    reason: str
    reporter_email: Optional[str] = None
    status: str
    created_at: datetime
