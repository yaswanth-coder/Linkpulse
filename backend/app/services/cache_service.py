"""Redis cache-aside and sliding-window rate-limit service with fail-open degradation."""

import json
import logging
import secrets
import time
from typing import Any, Dict, Optional, Tuple

import redis
from redis.exceptions import RedisError

from app.config import get_settings

logger = logging.getLogger(__name__)


class CacheService:
    """Wrapper around Redis that fails open whenever Redis is unavailable."""

    def __init__(self, redis_url: Optional[str] = None) -> None:
        settings = get_settings()
        self._redis_url = redis_url or settings.REDIS_URL
        self._client: Optional[redis.Redis] = None
        self._is_testing_client: bool = False
        self._cooldown_until: float = 0.0
        self._cooldown_seconds: float = 5.0

    def _record_failure(self) -> None:
        if not self._is_testing_client:
            self._cooldown_until = time.monotonic() + self._cooldown_seconds

    def _get_client(self) -> Optional[redis.Redis]:
        if not self._is_testing_client and time.monotonic() < self._cooldown_until:
            return None
        if self._client is None:
            try:
                self._client = redis.Redis.from_url(
                    self._redis_url,
                    decode_responses=True,
                    socket_connect_timeout=1.0,
                    socket_timeout=1.0,
                )
            except Exception as exc:
                logger.warning("Failed to initialize Redis client: %s", exc)
                self._record_failure()
                return None
        return self._client

    def set_client_for_testing(self, client: Optional[Any]) -> None:
        """Allow dependency injection or testing overrides."""
        self._client = client
        self._is_testing_client = client is not None
        if client is not None:
            self._cooldown_until = 0.0

    def ping(self) -> bool:
        client = self._get_client()
        if client is None:
            return False
        try:
            return bool(client.ping())
        except RedisError as exc:
            logger.warning("Redis ping failed: %s", exc)
            self._record_failure()
            return False

    @staticmethod
    def _url_key(short_code: str) -> str:
        return f"link:{short_code}"

    def get_cached_url(self, short_code: str) -> Optional[Dict[str, Any]]:
        client = self._get_client()
        if client is None:
            return None
        try:
            raw = client.get(self._url_key(short_code))
            if not raw:
                return None
            return json.loads(raw)
        except (RedisError, json.JSONDecodeError, Exception) as exc:
            logger.warning("Redis cache read error for %s: %s", short_code, exc)
            if isinstance(exc, RedisError):
                self._record_failure()
            return None

    def set_cached_url(
        self, short_code: str, payload: Dict[str, Any], ttl_seconds: Optional[int] = None
    ) -> None:
        client = self._get_client()
        if client is None:
            return
        ttl = ttl_seconds if ttl_seconds is not None else get_settings().CACHE_TTL_SECONDS
        if ttl <= 0:
            return
        try:
            client.setex(self._url_key(short_code), ttl, json.dumps(payload))
        except (RedisError, TypeError, Exception) as exc:
            logger.warning("Redis cache write error for %s: %s", short_code, exc)
            if isinstance(exc, RedisError):
                self._record_failure()

    def invalidate_url(self, short_code: str) -> None:
        client = self._get_client()
        if client is None:
            return
        try:
            client.delete(self._url_key(short_code))
        except (RedisError, Exception) as exc:
            logger.warning("Redis cache delete error for %s: %s", short_code, exc)
            if isinstance(exc, RedisError):
                self._record_failure()

    def check_sliding_window_rate_limit(
        self, key: str, limit: int, window_seconds: int = 60
    ) -> Tuple[bool, int, int]:
        """Enforce a Redis sliding-window rate limit; skip limiting (fail open) if Redis is down.

        Returns (allowed, remaining, retry_after_seconds).
        """
        if limit <= 0:
            return True, 0, 0

        client = self._get_client()
        if client is None:
            return True, limit, 0

        now_ms = int(time.time() * 1000)
        window_ms = window_seconds * 1000
        window_start_ms = now_ms - window_ms

        try:
            pipe = client.pipeline()
            pipe.zremrangebyscore(key, 0, window_start_ms)
            pipe.zcard(key)
            _, current_count = pipe.execute()
            current_count = int(current_count)

            if current_count >= limit:
                oldest = client.zrange(key, 0, 0, withscores=True)
                if oldest:
                    oldest_ms = int(oldest[0][1])
                    retry_after = max(1, int((oldest_ms + window_ms - now_ms + 999) // 1000))
                else:
                    retry_after = window_seconds
                return False, 0, retry_after

            member = f"{now_ms}:{secrets.token_hex(4)}"
            write_pipe = client.pipeline()
            write_pipe.zadd(key, {member: now_ms})
            write_pipe.expire(key, window_seconds)
            write_pipe.execute()

            remaining = max(0, limit - current_count - 1)
            return True, remaining, 0
        except (RedisError, Exception) as exc:
            logger.warning("Redis rate limit unavailable, skipping limit: %s", exc)
            if isinstance(exc, RedisError):
                self._record_failure()
            return True, limit, 0


cache_service = CacheService()
