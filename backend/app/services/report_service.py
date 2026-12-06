"""Abuse report submission service."""

import uuid
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.short_url import AbuseReport, ShortUrl
from app.repositories.url_repository import UrlRepository
from app.schemas.url import AbuseReportCreateRequest


class ReportService:
    """Service layer for submitting abuse reports against short URLs."""

    def __init__(self, db: Session) -> None:
        self.repo = UrlRepository(db)

    def report_abuse(
        self,
        payload: AbuseReportCreateRequest,
        url_id: Optional[uuid.UUID] = None,
    ) -> AbuseReport:
        short_url: Optional[ShortUrl] = None
        if url_id is not None:
            short_url = self.repo.get_by_id(url_id)
        elif payload.short_code and payload.short_code.strip():
            short_url = self.repo.get_by_short_code(payload.short_code.strip().lstrip("/"))
        else:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="short_code is required to submit an abuse report.",
            )

        if short_url is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target short URL not found.")

        return self.repo.create_abuse_report(
            short_url_id=short_url.id,
            reason=payload.reason,
            reporter_email=payload.reporter_email,
        )
