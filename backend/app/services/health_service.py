"""Health status orchestration service."""

from typing import Dict, Tuple

from sqlalchemy.orm import Session

from app.repositories.health_repository import HealthRepository
from app.services.cache_service import cache_service


class HealthService:
    """Service layer checking database and cache connectivity."""

    def __init__(self, db: Session) -> None:
        self.repo = HealthRepository(db)

    def get_health_status(self) -> Tuple[int, Dict[str, str]]:
        db_ok = self.repo.ping_database()
        redis_ok = cache_service.ping()
        payload = {
            "status": "ok" if db_ok else "degraded",
            "database": "connected" if db_ok else "unavailable",
            "cache": "connected" if redis_ok else "unavailable",
        }
        return (200 if db_ok else 503), payload
