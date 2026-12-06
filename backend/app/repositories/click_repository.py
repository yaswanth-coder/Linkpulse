"""Click event data access and SQL aggregation repository."""

import uuid
from datetime import datetime
from typing import Dict, Iterator, List, Optional, Tuple

from sqlalchemy import case, distinct, func, select
from sqlalchemy.orm import Session

from app.models.click_event import ClickEvent
from app.models.short_url import ShortUrl


class ClickRepository:
    """Data access and SQL aggregation queries for click events."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create_click(
        self,
        short_url_id: uuid.UUID,
        country: str,
        city: str,
        device_type: str,
        browser: str,
        operating_system: str,
        referrer: str,
        visitor_hash: str,
        is_bot: bool,
        utm_source: Optional[str] = None,
        utm_medium: Optional[str] = None,
        utm_campaign: Optional[str] = None,
    ) -> ClickEvent:
        event = ClickEvent(
            short_url_id=short_url_id,
            country=country,
            city=city,
            device_type=device_type,
            browser=browser,
            operating_system=operating_system,
            referrer=referrer,
            visitor_hash=visitor_hash,
            is_bot=is_bot,
            utm_source=utm_source,
            utm_medium=utm_medium,
            utm_campaign=utm_campaign,
        )
        self.db.add(event)
        self.db.commit()
        self.db.refresh(event)
        return event

    @staticmethod
    def _apply_scope(
        stmt,
        url_ids: Optional[List[uuid.UUID]] = None,
        user_id: Optional[uuid.UUID] = None,
    ):
        if user_id is not None:
            return stmt.join(ShortUrl, ClickEvent.short_url_id == ShortUrl.id).where(
                ShortUrl.user_id == user_id
            )
        return stmt.where(ClickEvent.short_url_id.in_(url_ids or []))

    def get_summary_counts(
        self,
        url_ids: Optional[List[uuid.UUID]] = None,
        start_at: Optional[datetime] = None,
        end_at: Optional[datetime] = None,
        *,
        user_id: Optional[uuid.UUID] = None,
    ) -> Tuple[int, int, int, int]:
        if user_id is None and not url_ids:
            return 0, 0, 0, 0
        stmt = select(
            func.count(ClickEvent.id),
            func.coalesce(func.sum(case((ClickEvent.is_bot.is_(False), 1), else_=0)), 0),
            func.coalesce(func.sum(case((ClickEvent.is_bot.is_(True), 1), else_=0)), 0),
            func.count(distinct(ClickEvent.visitor_hash)),
        )
        stmt = self._apply_scope(stmt, url_ids=url_ids, user_id=user_id)

        if start_at:
            stmt = stmt.where(ClickEvent.clicked_at >= start_at)
        if end_at:
            stmt = stmt.where(ClickEvent.clicked_at <= end_at)

        row = self.db.execute(stmt).one()
        return int(row[0] or 0), int(row[1] or 0), int(row[2] or 0), int(row[3] or 0)

    def get_daily_clicks(
        self,
        url_ids: Optional[List[uuid.UUID]] = None,
        start_at: Optional[datetime] = None,
        end_at: Optional[datetime] = None,
        *,
        user_id: Optional[uuid.UUID] = None,
    ) -> List[Tuple[str, int, int, int]]:
        if user_id is None and not url_ids:
            return []
        dialect_name = self.db.bind.dialect.name if self.db.bind is not None else "mysql"
        if dialect_name in {"sqlite", "mysql"}:
            date_expr = func.date(ClickEvent.clicked_at)
        else:
            date_expr = func.date(func.date_trunc("day", ClickEvent.clicked_at))

        stmt = select(
            date_expr.label("day"),
            func.count(ClickEvent.id),
            func.coalesce(func.sum(case((ClickEvent.is_bot.is_(False), 1), else_=0)), 0),
            func.count(distinct(ClickEvent.visitor_hash)),
        )
        stmt = self._apply_scope(stmt, url_ids=url_ids, user_id=user_id)
        if start_at:
            stmt = stmt.where(ClickEvent.clicked_at >= start_at)
        if end_at:
            stmt = stmt.where(ClickEvent.clicked_at <= end_at)

        stmt = stmt.group_by(date_expr).order_by(date_expr.asc())
        rows = self.db.execute(stmt).all()
        return [(str(r[0]), int(r[1]), int(r[2]), int(r[3])) for r in rows]

    def get_hourly_clicks(
        self,
        url_ids: List[uuid.UUID],
        start_at: Optional[datetime] = None,
        end_at: Optional[datetime] = None,
    ) -> Dict[int, int]:
        if not url_ids:
            return {}
        dialect_name = self.db.bind.dialect.name if self.db.bind is not None else "mysql"
        if dialect_name == "sqlite":
            hour_expr = func.cast(func.strftime("%H", ClickEvent.clicked_at), type_=ClickEvent.id.type)
        else:
            hour_expr = func.extract("hour", ClickEvent.clicked_at)

        stmt = select(hour_expr.label("hr"), func.count(ClickEvent.id)).where(
            ClickEvent.short_url_id.in_(url_ids)
        )
        if start_at:
            stmt = stmt.where(ClickEvent.clicked_at >= start_at)
        if end_at:
            stmt = stmt.where(ClickEvent.clicked_at <= end_at)

        stmt = stmt.group_by(hour_expr)
        rows = self.db.execute(stmt).all()
        return {int(r[0]): int(r[1]) for r in rows if r[0] is not None}

    def get_dimension_breakdown(
        self,
        url_ids: Optional[List[uuid.UUID]],
        column_name: str,
        start_at: Optional[datetime] = None,
        end_at: Optional[datetime] = None,
        limit: int = 20,
        *,
        user_id: Optional[uuid.UUID] = None,
    ) -> List[Tuple[str, int]]:
        if user_id is None and not url_ids:
            return []
        column_map = {
            "device_type": ClickEvent.device_type,
            "browser": ClickEvent.browser,
            "operating_system": ClickEvent.operating_system,
            "referrer": ClickEvent.referrer,
            "country": ClickEvent.country,
        }
        col = column_map[column_name]
        stmt = select(col, func.count(ClickEvent.id).label("cnt"))
        stmt = self._apply_scope(stmt, url_ids=url_ids, user_id=user_id)
        if start_at:
            stmt = stmt.where(ClickEvent.clicked_at >= start_at)
        if end_at:
            stmt = stmt.where(ClickEvent.clicked_at <= end_at)

        stmt = stmt.group_by(col).order_by(func.count(ClickEvent.id).desc()).limit(limit)
        rows = self.db.execute(stmt).all()
        return [(str(r[0] or "Unknown"), int(r[1])) for r in rows]

    def get_city_breakdown(
        self,
        url_ids: Optional[List[uuid.UUID]] = None,
        start_at: Optional[datetime] = None,
        end_at: Optional[datetime] = None,
        limit: int = 20,
        *,
        user_id: Optional[uuid.UUID] = None,
    ) -> List[Tuple[str, str, int]]:
        if user_id is None and not url_ids:
            return []
        stmt = select(
            ClickEvent.country,
            ClickEvent.city,
            func.count(ClickEvent.id).label("cnt"),
        )
        stmt = self._apply_scope(stmt, url_ids=url_ids, user_id=user_id)
        if start_at:
            stmt = stmt.where(ClickEvent.clicked_at >= start_at)
        if end_at:
            stmt = stmt.where(ClickEvent.clicked_at <= end_at)

        stmt = (
            stmt.group_by(ClickEvent.country, ClickEvent.city)
            .order_by(func.count(ClickEvent.id).desc())
            .limit(limit)
        )
        rows = self.db.execute(stmt).all()
        return [(str(r[0] or "Unknown"), str(r[1] or "Unknown"), int(r[2])) for r in rows]

    def iter_clicks_for_export(
        self,
        short_url_id: uuid.UUID,
        start_at: Optional[datetime] = None,
        end_at: Optional[datetime] = None,
    ) -> Iterator[ClickEvent]:
        stmt = select(ClickEvent).where(ClickEvent.short_url_id == short_url_id)
        if start_at:
            stmt = stmt.where(ClickEvent.clicked_at >= start_at)
        if end_at:
            stmt = stmt.where(ClickEvent.clicked_at <= end_at)
        stmt = stmt.order_by(ClickEvent.clicked_at.desc()).execution_options(yield_per=500)
        for row in self.db.scalars(stmt):
            yield row

    def get_campaign_analytics(self, user_id: uuid.UUID) -> List[Tuple[Optional[str], Optional[str], Optional[str], int, int, int]]:
        stmt = (
            select(
                ShortUrl.utm_source,
                ShortUrl.utm_medium,
                ShortUrl.utm_campaign,
                func.count(distinct(ShortUrl.id)),
                func.count(ClickEvent.id),
                func.count(distinct(ClickEvent.visitor_hash)),
            )
            .outerjoin(ClickEvent, ClickEvent.short_url_id == ShortUrl.id)
            .where(
                ShortUrl.user_id == user_id,
                (
                    ShortUrl.utm_source.is_not(None)
                    | ShortUrl.utm_medium.is_not(None)
                    | ShortUrl.utm_campaign.is_not(None)
                ),
            )
            .group_by(ShortUrl.utm_source, ShortUrl.utm_medium, ShortUrl.utm_campaign)
            .order_by(func.count(ClickEvent.id).desc())
        )
        rows = self.db.execute(stmt).all()
        return [(r[0], r[1], r[2], int(r[3]), int(r[4]), int(r[5])) for r in rows]

    def count_all_platform_clicks(self) -> int:
        return int(self.db.scalar(select(func.count(ClickEvent.id))) or 0)
