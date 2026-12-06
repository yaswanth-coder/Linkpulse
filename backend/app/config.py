"""Application configuration settings loaded from environment variables."""

from functools import lru_cache
from typing import List

from pydantic import field_validator, model_validator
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
    LOG_LEVEL: str = "INFO"

    DATABASE_URL: str = "mysql+pymysql://user:password@localhost:3306/linkpulse"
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
    GEOIP_HTTP_FALLBACK: bool = True
    GEOIP_RESOLVE_LOCAL_HOST: bool = True

    ALLOW_GUEST_SHORTENING: bool = True
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"

    RATE_LIMIT_REQUESTS_PER_MINUTE: int = 120
    AUTH_RATE_LIMIT_PER_MINUTE: int = 20
    TRUST_PROXY_HEADERS: bool = False
    TRUSTED_PROXY_IPS: str = "127.0.0.1,::1,172.16.0.0/12"

    @field_validator("SHORT_CODE_LENGTH")
    @classmethod
    def validate_short_code_length(cls, value: int) -> int:
        if value < 4 or value > 16:
            raise ValueError("SHORT_CODE_LENGTH must be between 4 and 16")
        return value

    @field_validator("CORS_ORIGINS")
    @classmethod
    def validate_cors_origins(cls, value: str) -> str:
        origins = [o.strip() for o in value.split(",") if o.strip()]
        if "*" in origins:
            raise ValueError("Wildcard '*' is not allowed in CORS_ORIGINS when credentials are enabled")
        return value

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.APP_ENV.lower() == "production":
            if self.SECRET_KEY.startswith("change-me") or len(self.SECRET_KEY) < 32:
                raise ValueError("Production SECRET_KEY must be a strong secret of at least 32 characters")
            self.COOKIE_SECURE = True
            if "TRUST_PROXY_HEADERS" not in self.model_fields_set:
                self.TRUST_PROXY_HEADERS = True
        return self

    @property
    def cors_origins_list(self) -> List[str]:
        origins = [origin.strip().rstrip("/") for origin in self.CORS_ORIGINS.split(",") if origin.strip()]
        return origins or [self.FRONTEND_URL.rstrip("/")]

    @property
    def trusted_proxy_ips_set(self) -> set[str]:
        return {ip.strip() for ip in self.TRUSTED_PROXY_IPS.split(",") if ip.strip()}


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
