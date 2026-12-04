"""Click event ORM model for link analytics."""

import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Optional

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.short_url import ShortUrl


def utcnow() -> datetime:
    """Return current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


class ClickEvent(Base):
    """Recorded click event for a shortened URL."""

    __tablename__ = "click_events"
    __table_args__ = (
        Index("ix_click_events_url_clicked_at", "short_url_id", "clicked_at"),
        Index("ix_click_events_url_visitor", "short_url_id", "visitor_hash"),
        Index("ix_click_events_url_country", "short_url_id", "country"),
        Index("ix_click_events_url_device", "short_url_id", "device_type"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    short_url_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("short_urls.id", ondelete="CASCADE"), nullable=False, index=True
    )
    clicked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    country: Mapped[str] = mapped_column(String(100), nullable=False, default="Unknown")
    city: Mapped[str] = mapped_column(String(100), nullable=False, default="Unknown")
    device_type: Mapped[str] = mapped_column(String(32), nullable=False, default="Unknown")
    browser: Mapped[str] = mapped_column(String(64), nullable=False, default="Unknown")
    operating_system: Mapped[str] = mapped_column(String(64), nullable=False, default="Unknown")
    referrer: Mapped[str] = mapped_column(Text, nullable=False, default="Direct")
    visitor_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    is_bot: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    utm_source: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    utm_medium: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    utm_campaign: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    short_url: Mapped["ShortUrl"] = relationship("ShortUrl", back_populates="clicks")
