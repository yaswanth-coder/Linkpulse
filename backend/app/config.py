"""Application configuration settings loaded from environment variables."""

from functools import lru_cache
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """LinkPulse backend configuration."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    APP_NAME: str = "LinkPulse"
    APP_ENV: str = "development"
    DEBUG: bool = False

    DATABASE_URL: str = "postgresql+psycopg://user:password@localhost:5432/linkpulse"
    REDIS_URL: str = "redis://localhost:6379/0"

    SECRET_KEY: str = "change-me-in-production-at-least-32-chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    SHORT_DOMAIN: str = "http://localhost:8000"
    FRONTEND_URL: str = "http://localhost:3000"
    SHORT_CODE_LENGTH: int = 7
    CACHE_TTL_SECONDS: int = 3600

    CORS_ORIGINS: str = "http://localhost:3000"
    GEOIP_DB_PATH: str = "./data/GeoLite2-City.mmdb"

    ALLOW_GUEST_SHORTENING: bool = True
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"

    RATE_LIMIT_REQUESTS_PER_MINUTE: int = 120
    AUTH_RATE_LIMIT_PER_MINUTE: int = 20

    @field_validator("SHORT_CODE_LENGTH")
    @classmethod
    def validate_short_code_length(cls, value: int) -> int:
        if value < 4 or value > 16:
            raise ValueError("SHORT_CODE_LENGTH must be between 4 and 16")
        return value

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
