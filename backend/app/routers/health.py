"""Health check API route verifying application and database connectivity."""

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.health_service import HealthService

router = APIRouter(tags=["Health"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    """Report application status and database/cache health without leaking secrets."""
    status_code, payload = HealthService(db).get_health_status()
    return JSONResponse(status_code=status_code, content=payload)
