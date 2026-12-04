"""Base62 short code generation service using cryptographic randomness."""

import secrets

from app.config import get_settings

BASE62_ALPHABET = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"


def generate_short_code(length: int | None = None) -> str:
    """Generate a random Base62 short code using Python's secrets module."""
    code_length = length if length is not None else get_settings().SHORT_CODE_LENGTH
    return "".join(secrets.choice(BASE62_ALPHABET) for _ in range(code_length))
