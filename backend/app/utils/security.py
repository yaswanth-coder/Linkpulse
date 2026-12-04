"""Password hashing, JWT management, API key hashing, and visitor hashing utilities."""

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Tuple

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.config import get_settings

_password_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    """Hash a plaintext password or link password using Argon2."""
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against its Argon2 hash."""
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, ValueError):
        return False


def hash_token(raw_token: str) -> str:
    """Compute a SHA-256 hex digest for storing refresh tokens or API keys."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_api_key() -> Tuple[str, str, str]:
    """Generate a raw API key, its display prefix, and its SHA-256 hash."""
    raw_secret = secrets.token_urlsafe(32)
    raw_key = f"lp_live_{raw_secret}"
    prefix = raw_key[:14]
    return raw_key, prefix, hash_token(raw_key)


def create_access_token(subject: str, role: str) -> Tuple[str, int]:
    """Create a signed JWT access token and return (token, expires_in_seconds)."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires_delta = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    expire_at = now + expires_delta
    payload: Dict[str, Any] = {
        "sub": subject,
        "role": role,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(expire_at.timestamp()),
        "jti": secrets.token_hex(8),
    }
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token, int(expires_delta.total_seconds())


def create_refresh_token(subject: str) -> Tuple[str, datetime]:
    """Create a signed JWT refresh token and return (token, expiration_datetime)."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire_at = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    payload: Dict[str, Any] = {
        "sub": subject,
        "type": "refresh",
        "iat": int(now.timestamp()),
        "exp": int(expire_at.timestamp()),
        "jti": secrets.token_hex(16),
    }
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token, expire_at


def decode_token(token: str, expected_type: str = "access") -> Dict[str, Any]:
    """Decode and validate a JWT token, raising jwt.InvalidTokenError on failure."""
    settings = get_settings()
    payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    if payload.get("type") != expected_type:
        raise jwt.InvalidTokenError("Invalid token type")
    if not payload.get("sub"):
        raise jwt.InvalidTokenError("Missing subject")
    return payload


def compute_visitor_hash(ip_address: str, user_agent: str) -> str:
    """Compute a privacy-preserving daily rotating HMAC hash for unique visitor estimates."""
    settings = get_settings()
    day_bucket = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    message = f"{day_bucket}|{ip_address}|{user_agent}".encode("utf-8")
    return hmac.new(settings.SECRET_KEY.encode("utf-8"), message, hashlib.sha256).hexdigest()
