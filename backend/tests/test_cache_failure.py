"""Redis cache-aside hit/miss, invalidation on edit/disable/enable/delete, and fail-open tests."""

from fastapi.testclient import TestClient
from redis.exceptions import ConnectionError as RedisConnectionError

from app.repositories.url_repository import UrlRepository
from app.services.cache_service import cache_service
from tests.conftest import register_and_login


class _FailingRedis:
    def get(self, *args, **kwargs):
        raise RedisConnectionError("Redis unavailable")

    def setex(self, *args, **kwargs):
        raise RedisConnectionError("Redis unavailable")

    def delete(self, *args, **kwargs):
        raise RedisConnectionError("Redis unavailable")

    def ping(self):
        raise RedisConnectionError("Redis unavailable")

    def pipeline(self):
        raise RedisConnectionError("Redis unavailable")

    def zrange(self, *args, **kwargs):
        raise RedisConnectionError("Redis unavailable")


class _InMemoryRedis:
    def __init__(self):
        self.store: dict[str, str] = {}
        self.zsets: dict[str, dict[str, float]] = {}
        self.get_calls = 0

    def get(self, key: str):
        self.get_calls += 1
        return self.store.get(key)

    def setex(self, key: str, ttl: int, value: str):
        self.store[key] = value

    def delete(self, key: str):
        self.store.pop(key, None)

    def ping(self):
        return True

    def zrange(self, key: str, start: int, end: int, withscores: bool = False):
        items = sorted(self.zsets.get(key, {}).items(), key=lambda x: x[1])
        sliced = items[start : None if end == -1 else end + 1]
        return sliced if withscores else [m for m, _ in sliced]

    def pipeline(self):
        parent = self

        class _Pipe:
            def __init__(self):
                self._ops = []

            def zremrangebyscore(self, key: str, min_score: float, max_score: float):
                def _op():
                    zset = parent.zsets.setdefault(key, {})
                    to_del = [m for m, s in zset.items() if min_score <= s <= max_score]
                    for m in to_del:
                        del zset[m]
                    return len(to_del)

                self._ops.append(_op)
                return self

            def zcard(self, key: str):
                self._ops.append(lambda: len(parent.zsets.get(key, {})))
                return self

            def zadd(self, key: str, mapping: dict[str, float]):
                def _op():
                    zset = parent.zsets.setdefault(key, {})
                    zset.update(mapping)
                    return len(mapping)

                self._ops.append(_op)
                return self

            def expire(self, key: str, ttl: int):
                self._ops.append(lambda: True)
                return self

            def execute(self):
                return [op() for op in self._ops]

        return _Pipe()


def test_cache_miss_then_hit_avoids_db_lookup(client: TestClient, monkeypatch):
    fake_redis = _InMemoryRedis()
    cache_service.set_client_for_testing(fake_redis)

    auth = register_and_login(client, email="cache_hit@example.com")
    created = client.post(
        "/api/v1/urls",
        json={"original_url": "https://example.com/cached-target"},
        headers=auth["headers"],
    ).json()
    code = created["short_code"]

    # Cache miss populates Redis under link:{code}
    r1 = client.get(f"/{code}", follow_redirects=False)
    assert r1.status_code == 302
    assert f"link:{code}" in fake_redis.store

    # Cache hit should not query PostgreSQL via UrlRepository.get_by_short_code
    def _fail_if_queried(*args, **kwargs):
        raise AssertionError("DB lookup should not run on Redis cache hit")

    monkeypatch.setattr(UrlRepository, "get_by_short_code", _fail_if_queried)
    r2 = client.get(f"/{code}", follow_redirects=False)
    assert r2.status_code == 302
    assert r2.headers["location"] == "https://example.com/cached-target"
    assert fake_redis.get_calls >= 2

    cache_service.set_client_for_testing(None)


def test_cache_invalidation_on_edit_disable_enable_and_delete(client: TestClient):
    fake_redis = _InMemoryRedis()
    cache_service.set_client_for_testing(fake_redis)

    auth = register_and_login(client, email="cache_inv@example.com")
    created = client.post(
        "/api/v1/urls",
        json={"original_url": "https://example.com/v1"},
        headers=auth["headers"],
    ).json()
    code = created["short_code"]
    url_id = created["id"]

    # Populate cache
    assert client.get(f"/{code}", follow_redirects=False).status_code == 302
    assert f"link:{code}" in fake_redis.store

    # Edit invalidates cache
    client.patch(
        f"/api/v1/urls/{url_id}",
        json={"original_url": "https://example.com/v2"},
        headers=auth["headers"],
    )
    assert f"link:{code}" not in fake_redis.store

    # Re-populate, then disable invalidates cache
    assert client.get(f"/{code}", follow_redirects=False).status_code == 302
    assert f"link:{code}" in fake_redis.store
    client.post(f"/api/v1/urls/{url_id}/disable", headers=auth["headers"])
    assert f"link:{code}" not in fake_redis.store
    assert client.get(f"/{code}", follow_redirects=False).status_code == 403

    # Enable invalidates cache and allows redirect again
    client.post(f"/api/v1/urls/{url_id}/enable", headers=auth["headers"])
    assert f"link:{code}" not in fake_redis.store
    assert client.get(f"/{code}", follow_redirects=False).status_code == 302
    assert f"link:{code}" in fake_redis.store

    # Delete invalidates cache
    client.delete(f"/api/v1/urls/{url_id}", headers=auth["headers"])
    assert f"link:{code}" not in fake_redis.store

    cache_service.set_client_for_testing(None)


def test_redirect_continues_when_redis_fails(client: TestClient):
    cache_service.set_client_for_testing(_FailingRedis())

    created = client.post(
        "/api/v1/urls",
        json={"original_url": "https://example.com/resilient"},
    ).json()

    resp = client.get(f"/{created['short_code']}", follow_redirects=False)
    assert resp.status_code == 302
    assert resp.headers["location"] == "https://example.com/resilient"

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["cache"] == "unavailable"

    cache_service.set_client_for_testing(None)
