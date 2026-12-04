"""Strict URL and custom alias validation utilities."""

import re
from urllib.parse import urlparse

from app.config import get_settings

RESERVED_ROUTES = frozenset(
    {
        "api",
        "dashboard",
        "login",
        "register",
        "settings",
        "admin",
        "docs",
        "redoc",
        "openapi.json",
        "health",
        "static",
        "_next",
        "favicon.ico",
        "robots.txt",
        "sitemap.xml",
        "auth",
        "urls",
        "analytics",
    }
)

_ALIAS_PATTERN = re.compile(r"^[a-zA-Z0-9_-]{3,32}$")
_SHORT_CODE_PATTERN = re.compile(r"^[a-zA-Z0-9_-]{3,64}$")
_HOSTNAME_PATTERN = re.compile(
    r"^(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,63}$|^localhost$|^(?:\d{1,3}\.){3}\d{1,3}$"
)


class UrlValidationError(ValueError):
    """Raised when a submitted URL or alias fails validation."""


def validate_destination_url(raw_url: str) -> str:
    """Validate and normalize a destination HTTP/HTTPS URL using urllib.parse."""
    if not raw_url or not isinstance(raw_url, str):
        raise UrlValidationError("Destination URL is required.")

    cleaned = raw_url.strip()
    if not cleaned:
        raise UrlValidationError("Destination URL cannot be empty.")

    if len(cleaned) > 2048:
        raise UrlValidationError("Destination URL exceeds maximum length of 2048 characters.")

    if any(ch.isspace() or ord(ch) < 32 for ch in cleaned):
        raise UrlValidationError("Destination URL contains invalid whitespace or control characters.")

    parsed = urlparse(cleaned)
    scheme = (parsed.scheme or "").lower()
    if scheme not in {"http", "https"}:
        raise UrlValidationError("Only http and https URLs are supported.")

    if not parsed.netloc or not parsed.hostname:
        raise UrlValidationError("Destination URL must include a valid hostname.")

    hostname = parsed.hostname.lower()
    if not _HOSTNAME_PATTERN.match(hostname):
        raise UrlValidationError("Destination URL hostname is invalid.")

    # Reject invalid IPv4 octets when an IPv4 literal is provided
    if all(part.isdigit() for part in hostname.split(".")):
        octets = [int(part) for part in hostname.split(".")]
        if len(octets) != 4 or any(octet < 0 or octet > 255 for octet in octets):
            raise UrlValidationError("Destination URL IP address is invalid.")

    try:
        port = parsed.port
    except ValueError as exc:
        raise UrlValidationError("Destination URL port is invalid.") from exc

    if port is not None and (port < 1 or port > 65535):
        raise UrlValidationError("Destination URL port is out of range.")

    short_domain = urlparse(get_settings().SHORT_DOMAIN)
    short_host = (short_domain.hostname or "").lower()
    short_port = short_domain.port or (443 if short_domain.scheme == "https" else 80)
    target_port = port or (443 if scheme == "https" else 80)
    if short_host and hostname == short_host and target_port == short_port:
        raise UrlValidationError("Destination URL cannot point to the LinkPulse short domain.")

    return cleaned


def validate_custom_alias(alias: str) -> str:
    """Validate a user-provided custom alias against character and reserved-route policies."""
    if not alias or not isinstance(alias, str):
        raise UrlValidationError("Custom alias cannot be empty.")

    cleaned = alias.strip().lstrip("/")
    if not _ALIAS_PATTERN.match(cleaned):
        raise UrlValidationError(
            "Custom alias must be 3-32 characters and contain only letters, numbers, hyphens, or underscores."
        )

    if cleaned.lower() in RESERVED_ROUTES:
        raise UrlValidationError(f"'{cleaned}' is a reserved route and cannot be used as an alias.")

    return cleaned


def is_valid_short_code_format(short_code: str) -> bool:
    """Return True if short_code matches allowed short code characters and length."""
    if not short_code:
        return False
    return bool(_SHORT_CODE_PATTERN.match(short_code))
