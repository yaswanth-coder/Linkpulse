"""Optional GeoIP lookup utility with MMDB, proxy headers, and cached HTTP fallback."""

import ipaddress
import logging
import threading
import time
from functools import lru_cache
from pathlib import Path
from typing import Dict, Mapping, Optional, Tuple
from urllib.parse import unquote

import geoip2.database
import httpx
from geoip2.errors import AddressNotFoundError

from app.config import get_settings

logger = logging.getLogger(__name__)

_CACHE_TTL_SECONDS = 3600.0
_FAILURE_COOLDOWN_SECONDS = 60.0
_MAX_CACHE_ENTRIES = 4096
_CACHE_LOCK = threading.Lock()
_GEO_CACHE: Dict[str, Tuple[float, str, str]] = {}

_COUNTRY_CODE_NAMES: Dict[str, str] = {
    "AE": "United Arab Emirates",
    "AU": "Australia",
    "BR": "Brazil",
    "CA": "Canada",
    "CH": "Switzerland",
    "CN": "China",
    "DE": "Germany",
    "ES": "Spain",
    "FR": "France",
    "GB": "United Kingdom",
    "HK": "Hong Kong",
    "ID": "Indonesia",
    "IE": "Ireland",
    "IL": "Israel",
    "IN": "India",
    "IT": "Italy",
    "JP": "Japan",
    "KR": "South Korea",
    "MX": "Mexico",
    "MY": "Malaysia",
    "NL": "Netherlands",
    "NO": "Norway",
    "NZ": "New Zealand",
    "PH": "Philippines",
    "PL": "Poland",
    "PT": "Portugal",
    "SE": "Sweden",
    "SG": "Singapore",
    "TH": "Thailand",
    "TR": "Turkey",
    "TW": "Taiwan",
    "UA": "Ukraine",
    "UK": "United Kingdom",
    "US": "United States",
    "VN": "Vietnam",
    "ZA": "South Africa",
}


def clear_geo_cache() -> None:
    """Clear in-memory GeoIP cache and MMDB reader cache (primarily for tests)."""
    with _CACHE_LOCK:
        _GEO_CACHE.clear()
    _get_geoip_reader.cache_clear()


@lru_cache(maxsize=1)
def _get_geoip_reader() -> Optional[geoip2.database.Reader]:
    """Lazily open the GeoLite2/DB-IP City database if configured and present."""
    settings = get_settings()
    db_path = Path(settings.GEOIP_DB_PATH)
    if not db_path.is_file():
        return None
    try:
        return geoip2.database.Reader(str(db_path))
    except Exception as exc:  # pragma: no cover - defensive fallback
        logger.warning("Failed to open GeoIP database at %s: %s", db_path, exc)
        return None


def _parse_ip(ip_address: Optional[str]) -> Optional[ipaddress.IPv4Address | ipaddress.IPv6Address]:
    if not ip_address:
        return None
    try:
        return ipaddress.ip_address(ip_address.strip())
    except ValueError:
        return None


def _is_public_ip_obj(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return not (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_reserved
        or ip_obj.is_multicast
        or ip_obj.is_link_local
    )


def _is_public_ip(ip_address: str) -> bool:
    ip_obj = _parse_ip(ip_address)
    return _is_public_ip_obj(ip_obj) if ip_obj is not None else False


def _sanitize_pair(country: Optional[str], city: Optional[str]) -> Tuple[str, str]:
    clean_country = (country or "").strip()[:100] or "Unknown"
    clean_city = (city or "").strip()[:100] or "Unknown"
    return clean_country, clean_city


def _lookup_mmdb(ip_address: str) -> Optional[Tuple[str, str]]:
    reader = _get_geoip_reader()
    if reader is None:
        return None
    try:
        response = reader.city(ip_address)
        country = response.country.name or "Unknown"
        city = response.city.name or "Unknown"
        if country == "Unknown" and city == "Unknown":
            return None
        return _sanitize_pair(country, city)
    except (AddressNotFoundError, ValueError):
        return None
    except Exception as exc:  # pragma: no cover
        logger.warning("GeoIP MMDB lookup error: %s", exc)
        return None


def _lookup_proxy_headers(headers: Optional[Mapping[str, str]]) -> Optional[Tuple[str, str]]:
    if not headers:
        return None
    lowered = {k.lower(): v for k, v in headers.items() if v}
    raw_country = (
        lowered.get("cf-ipcountry")
        or lowered.get("x-vercel-ip-country")
        or lowered.get("x-geo-country")
    )
    raw_city = (
        lowered.get("cf-ipcity")
        or lowered.get("x-vercel-ip-city")
        or lowered.get("x-geo-city")
    )
    if not raw_country and not raw_city:
        return None

    country_clean = (raw_country or "").strip()
    if country_clean.upper() in {"XX", "T1"}:
        country_clean = ""
    elif len(country_clean) == 2:
        country_clean = _COUNTRY_CODE_NAMES.get(country_clean.upper(), country_clean.upper())

    city_clean = unquote((raw_city or "").strip())
    if not country_clean and not city_clean:
        return None
    return _sanitize_pair(country_clean, city_clean)


def _fetch_http_geo(target_ip: Optional[str]) -> Optional[Tuple[str, str]]:
    """Query public IP geolocation APIs with short timeouts; returns None on failure."""
    ipwho_url = f"https://ipwho.is/{target_ip}" if target_ip else "https://ipwho.is/"
    ip_api_url = (
        f"http://ip-api.com/json/{target_ip}?fields=status,country,city"
        if target_ip
        else "http://ip-api.com/json/?fields=status,country,city"
    )

    try:
        resp = httpx.get(ipwho_url, timeout=1.5)
        if resp.status_code == 200:
            data = resp.json()
            if data.get("success") is True:
                country = data.get("country")
                city = data.get("city")
                if country or city:
                    return _sanitize_pair(country, city)
    except Exception as exc:
        logger.debug("Primary HTTP GeoIP lookup failed (%s): %s", ipwho_url, exc)

    try:
        resp = httpx.get(ip_api_url, timeout=1.5)
        if resp.status_code == 200:
            data = resp.json()
            if data.get("status") == "success":
                country = data.get("country")
                city = data.get("city")
                if country or city:
                    return _sanitize_pair(country, city)
    except Exception as exc:
        logger.debug("Fallback HTTP GeoIP lookup failed (%s): %s", ip_api_url, exc)

    return None


def _lookup_http_cached(cache_key: str, target_ip: Optional[str]) -> Tuple[str, str]:
    now = time.monotonic()
    with _CACHE_LOCK:
        cached = _GEO_CACHE.get(cache_key)
        if cached is not None and cached[0] > now:
            return cached[1], cached[2]

    resolved = _fetch_http_geo(target_ip)
    with _CACHE_LOCK:
        if len(_GEO_CACHE) >= _MAX_CACHE_ENTRIES:
            _GEO_CACHE.clear()
        if resolved is not None:
            _GEO_CACHE[cache_key] = (now + _CACHE_TTL_SECONDS, resolved[0], resolved[1])
            return resolved
        _GEO_CACHE[cache_key] = (now + _FAILURE_COOLDOWN_SECONDS, "Unknown", "Unknown")
    return "Unknown", "Unknown"


def lookup_geo(
    ip_address: str | None, headers: Optional[Mapping[str, str]] = None
) -> Tuple[str, str]:
    """Return approximate (country, city) for an IP address, or ('Unknown', 'Unknown')."""
    ip_obj = _parse_ip(ip_address)
    settings = get_settings()

    if ip_obj is not None and _is_public_ip_obj(ip_obj):
        mmdb_result = _lookup_mmdb(str(ip_obj))
        if mmdb_result is not None:
            return mmdb_result

        header_result = _lookup_proxy_headers(headers)
        if header_result is not None:
            return header_result

        if settings.GEOIP_HTTP_FALLBACK:
            return _lookup_http_cached(str(ip_obj), str(ip_obj))
        return "Unknown", "Unknown"

    header_result = _lookup_proxy_headers(headers)
    if header_result is not None:
        return header_result

    if (
        ip_obj is not None
        and settings.GEOIP_HTTP_FALLBACK
        and settings.GEOIP_RESOLVE_LOCAL_HOST
        and settings.APP_ENV.lower() != "production"
    ):
        return _lookup_http_cached("__local_host__", None)

    return "Unknown", "Unknown"
