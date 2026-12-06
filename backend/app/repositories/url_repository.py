"""Short URL and abuse report data access repository."""

import uuid
from datetime import datetime, timezone
from typing import List, Optional, Tuple

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session, joinedload

from app.models.short_url import AbuseReport, ShortUrl


class UrlRepository:
    """Data access methods for short URLs and abuse reports."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, url_id: uuid.UUID) -> Optional[ShortUrl]:
        return self.db.get(ShortUrl, url_id)

    def get_by_short_code(self, short_code: str) -> Optional[ShortUrl]:
        stmt = select(ShortUrl).where(ShortUrl.short_code == short_code)
        return self.db.scalar(stmt)

    def exists_short_code(self, short_code: str) -> bool:
        stmt = select(ShortUrl.id).where(ShortUrl.short_code == short_code)
        return self.db.scalar(stmt) is not None

    def create(self, short_url: ShortUrl) -> ShortUrl:
        self.db.add(short_url)
        self.db.commit()
        self.db.refresh(short_url)
        return short_url

    def update(self, short_url: ShortUrl) -> ShortUrl:
        self.db.add(short_url)
        self.db.commit()
        self.db.refresh(short_url)
        return short_url

    def delete(self, short_url: ShortUrl) -> None:
        self.db.delete(short_url)
        self.db.commit()

    def increment_click_count(self, url_id: uuid.UUID) -> None:
        stmt = (
            update(ShortUrl)
            .where(ShortUrl.id == url_id)
            .values(click_count=ShortUrl.click_count + 1)
        )
        self.db.execute(stmt)
        self.db.commit()

    def list_user_urls(
        self,
        user_id: uuid.UUID,
        search: Optional[str] = None,
        status: Optional[str] = None,
        created_from: Optional[datetime] = None,
        created_to: Optional[datetime] = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
        page: int = 1,
        page_size: int = 10,
    ) -> Tuple[List[ShortUrl], int]:
        stmt = select(ShortUrl).where(ShortUrl.user_id == user_id)
        now = datetime.now(timezone.utc)

        if search:
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    ShortUrl.title.ilike(pattern),
                    ShortUrl.short_code.ilike(pattern),
                    ShortUrl.original_url.ilike(pattern),
                )
            )

        if status == "active":
            stmt = stmt.where(
                ShortUrl.is_active.is_(True),
                or_(ShortUrl.expires_at.is_(None), ShortUrl.expires_at > now),
            )
        elif status == "disabled":
            stmt = stmt.where(ShortUrl.is_active.is_(False))
        elif status == "expired":
            stmt = stmt.where(ShortUrl.expires_at.is_not(None), ShortUrl.expires_at <= now)

        if created_from:
            stmt = stmt.where(ShortUrl.created_at >= created_from)
        if created_to:
            stmt = stmt.where(ShortUrl.created_at <= created_to)

        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = int(self.db.scalar(count_stmt) or 0)

        sort_column_map = {
            "created_at": ShortUrl.created_at,
            "click_count": ShortUrl.click_count,
            "title": ShortUrl.title,
            "short_code": ShortUrl.short_code,
            "expires_at": ShortUrl.expires_at,
        }
        sort_col = sort_column_map.get(sort_by, ShortUrl.created_at)
        order_expr = sort_col.asc() if sort_order == "asc" else sort_col.desc()

        offset = (page - 1) * page_size
        items = list(self.db.scalars(stmt.order_by(order_expr).offset(offset).limit(page_size)).all())
        return items, total

    def count_platform_links(self) -> tuple[int, int]:
        total = self.db.scalar(select(func.count(ShortUrl.id))) or 0
        active = self.db.scalar(select(func.count(ShortUrl.id)).where(ShortUrl.is_active.is_(True))) or 0
        return int(total), int(active)

    def create_abuse_report(
        self, short_url_id: uuid.UUID, reason: str, reporter_email: Optional[str]
    ) -> AbuseReport:
        report = AbuseReport(
            short_url_id=short_url_id,
            reason=reason.strip(),
            reporter_email=reporter_email.strip().lower() if reporter_email else None,
        )
        self.db.add(report)
        self.db.commit()
        self.db.refresh(report)
        return report

    def list_abuse_reports(self, limit: int = 50, offset: int = 0) -> List[AbuseReport]:
        stmt = (
            select(AbuseReport)
            .options(joinedload(AbuseReport.short_url))
            .order_by(AbuseReport.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self.db.scalars(stmt).unique().all())

    def get_abuse_report(self, report_id: uuid.UUID) -> Optional[AbuseReport]:
        stmt = (
            select(AbuseReport)
            .options(joinedload(AbuseReport.short_url))
            .where(AbuseReport.id == report_id)
        )
        return self.db.scalar(stmt)

    def update_abuse_report(self, report: AbuseReport) -> AbuseReport:
        self.db.add(report)
        self.db.commit()
        self.db.refresh(report)
        return report

    def count_reports(self) -> tuple[int, int]:
        total = self.db.scalar(select(func.count(AbuseReport.id))) or 0
        pending = (
            self.db.scalar(select(func.count(AbuseReport.id)).where(AbuseReport.status == "pending")) or 0
        )
        return int(total), int(pending)
