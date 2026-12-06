"""Redis sliding-window rate limiting and fail-open tests."""

from fastapi.testclient import TestClient

from app.config import get_settings
from app.services.cache_service import cache_service
from tests.conftest import register_and_login
from tests.test_cache_failure import _FailingRedis, _InMemoryRedis


def test_redirect_and_auth_rate_limit_return_429_with_retry_after(client: TestClient, monkeypatch):
    fake_redis = _InMemoryRedis()
    cache_service.set_client_for_testing(fake_redis)

    settings = get_settings()
    monkeypatch.setattr(settings, "AUTH_RATE_LIMIT_PER_MINUTE", 3)
    monkeypatch.setattr(settings, "RATE_LIMIT_REQUESTS_PER_MINUTE", 4)

    # Auth endpoints limited per IP
    auth_responses = [
        client.post("/api/v1/auth/login", json={"email": "x@example.com", "password": "bad"})
        for _ in range(4)
    ]
    assert auth_responses[-1].status_code == 429
    assert "Retry-After" in auth_responses[-1].headers

    # Redirect endpoints limited per IP
    created = client.post(
        "/api/v1/urls",
        json={"original_url": "https://example.com/rl-target"},
    ).json()
    code = created["short_code"]
    redir_responses = [client.get(f"/{code}", follow_redirects=False) for _ in range(5)]
    assert redir_responses[-1].status_code == 429
    assert int(redir_responses[-1].headers["Retry-After"]) >= 1

    cache_service.set_client_for_testing(None)


def test_link_creation_rate_limited_per_user(client: TestClient, monkeypatch):
    fake_redis = _InMemoryRedis()
    cache_service.set_client_for_testing(fake_redis)

    alice = register_and_login(client, email="rl_alice@example.com")
    bob = register_and_login(client, email="rl_bob@example.com")

    settings = get_settings()
    monkeypatch.setattr(settings, "RATE_LIMIT_REQUESTS_PER_MINUTE", 2)

    assert (
        client.post(
            "/api/v1/urls",
            json={"original_url": "https://example.com/a1"},
            headers=alice["headers"],
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/urls",
            json={"original_url": "https://example.com/a2"},
            headers=alice["headers"],
        ).status_code
        == 201
    )
    blocked = client.post(
        "/api/v1/urls",
        json={"original_url": "https://example.com/a3"},
        headers=alice["headers"],
    )
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers

    # Different user (Bob) has an independent per-user quota
    bob_resp = client.post(
        "/api/v1/urls",
        json={"original_url": "https://example.com/b1"},
        headers=bob["headers"],
    )
    assert bob_resp.status_code == 201

    cache_service.set_client_for_testing(None)


def test_rate_limiter_skips_when_redis_is_down(client: TestClient, monkeypatch):
    cache_service.set_client_for_testing(_FailingRedis())
    settings = get_settings()
    monkeypatch.setattr(settings, "AUTH_RATE_LIMIT_PER_MINUTE", 1)

    statuses = [
        client.post("/api/v1/auth/login", json={"email": "down@example.com", "password": "bad"}).status_code
        for _ in range(4)
    ]
    assert 429 not in statuses

    cache_service.set_client_for_testing(None)


def test_x_forwarded_for_spoofing_does_not_bypass_rate_limit(client: TestClient, monkeypatch):
    fake_redis = _InMemoryRedis()
    cache_service.set_client_for_testing(fake_redis)

    settings = get_settings()
    monkeypatch.setattr(settings, "AUTH_RATE_LIMIT_PER_MINUTE", 2)
    monkeypatch.setattr(settings, "TRUST_PROXY_HEADERS", False)

    # Spoofing a different X-Forwarded-For IP on every attempt must still trigger 429
    responses = [
        client.post(
            "/api/v1/auth/login",
            json={"email": "spoof@example.com", "password": "bad"},
            headers={"X-Forwarded-For": f"198.51.100.{i + 1}"},
        )
        for i in range(3)
    ]
    assert responses[-1].status_code == 429

    cache_service.set_client_for_testing(None)
