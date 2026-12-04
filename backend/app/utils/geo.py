"""Optional GeoIP lookup utility with graceful fallback to Unknown."""

import ipaddress
import logging
from functools import lru_cache
from pathlib import Path
from typing import Optional, Tuple

import geoip2.database
from geoip2.errors import AddressNotFoundError

from app.config import get_settings

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _get_geoip_reader() -> Optional[geoip2.database.Reader]:
    """Lazily open the GeoLite2 City database if configured and present."""
    settings = get_settings()
    db_path = Path(settings.GEOIP_DB_PATH)
    if not db_path.is_file():
        return None
    try:
        return geoip2.database.Reader(str(db_path))
    except Exception as exc:  # pragma: no cover - defensive fallback
        logger.warning("Failed to open GeoIP database at %s: %s", db_path, exc)
        return None


def _is_public_ip(ip_address: str) -> bool:
    try:
        ip_obj = ipaddress.ip_address(ip_address)
        return not (ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_reserved or ip_obj.is_multicast)
    except ValueError:
        return False


def lookup_geo(ip_address: str | None) -> Tuple[str, str]:
    """Return approximate (country, city) for an IP address, or ('Unknown', 'Unknown')."""
    if not ip_address or not _is_public_ip(ip_address):
        return "Unknown", "Unknown"

    reader = _get_geoip_reader()
    if reader is None:
        return "Unknown", "Unknown"

    try:
        response = reader.city(ip_address)
        country = response.country.name or "Unknown"
        city = response.city.name or "Unknown"
        return country[:100], city[:100]
    except (AddressNotFoundError, ValueError):
        return "Unknown", "Unknown"
    except Exception as exc:  # pragma: no cover
        logger.warning("GeoIP lookup error: %s", exc)
        return "Unknown", "Unknown"
