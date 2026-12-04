"""Short URL creation, validation, collision retry, custom aliases, and ownership tests."""

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.config import get_settings
from app.services import shortcode_service
from tests.conftest import register_and_login


def test_guest_short_url_and_url_validation(client: TestClient):
    ok_resp = client.post(
        "/api/v1/urls",
        json={"original_url": "https://example.com/products/mobile"},
    )
    assert ok_resp.status_code == 201
    body = ok_resp.json()
    assert len(body["short_code"]) == 7
    assert body["short_url"].endswith(f"/{body['short_code']}")

    for bad_url in [
        "javascript:alert(1)",
        "data:text/html,<script>alert(1)</script>",
        "file:///etc/passwd",
        "not-a-url",
        "",
        "ftp://example.com/file",
        "http://localhost:8000/abc1234",
        f"https://example.com/{'a' * 2040}",
    ]:
        bad_resp = client.post("/api/v1/urls", json={"original_url": bad_url})
        assert bad_resp.status_code == 422


def test_guest_shortening_disabled_by_config(client: TestClient, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "ALLOW_GUEST_SHORTENING", False)
    resp = client.post("/api/v1/urls", json={"original_url": "https://example.com/guest"})
    assert resp.status_code == 401


def test_short_code_collision_retry_and_exhaustion(client: TestClient, monkeypatch):
    first = client.post("/api/v1/urls", json={"original_url": "https://example.com/one"})
    assert first.status_code == 201
    existing_code = first.json()["short_code"]

    sequence = iter([existing_code, "Fr3sh99"])
    monkeypatch.setattr(shortcode_service, "generate_short_code", lambda: next(sequence))

    retried = client.post("/api/v1/urls", json={"original_url": "https://example.com/two"})
    assert retried.status_code == 201
    assert retried.json()["short_code"] == "Fr3sh99"

    # Exhaust max 5 collision retries
    monkeypatch.setattr(shortcode_service, "generate_short_code", lambda: existing_code)
    exhausted = client.post("/api/v1/urls", json={"original_url": "https://example.com/three"})
    assert exhausted.status_code == 500


def test_custom_aliases_and_reserved_routes(client: TestClient):
    auth = register_and_login(client, email="alias@example.com")

    created = client.post(
        "/api/v1/urls",
        json={"original_url": "https://example.com/portfolio", "custom_alias": "portfolio"},
        headers=auth["headers"],
    )
    assert created.status_code == 201
    assert created.json()["short_code"] == "portfolio"

    duplicate = client.post(
        "/api/v1/urls",
        json={"original_url": "https://example.com/other", "custom_alias": "portfolio"},
        headers=auth["headers"],
    )
    assert duplicate.status_code == 409

    for bad_alias in ["ab", "a" * 33, "bad alias!", "api", "dashboard", "login", "admin", "health", "_next", "static"]:
        res_resp = client.post(
            "/api/v1/urls",
            json={"original_url": "https://example.com", "custom_alias": bad_alias},
            headers=auth["headers"],
        )
        assert res_resp.status_code == 422


def test_pagination_filtering_and_ownership_isolation(client: TestClient):
    alice = register_and_login(client, email="alice_urls@example.com")
    bob = register_and_login(client, email="bob_urls@example.com")

    future = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()
    created = client.post(
        "/api/v1/urls",
        json={
            "original_url": "https://example.com/launch",
            "title": "Product Launch",
            "expires_at": future,
        },
        headers=alice["headers"],
    )
    assert created.status_code == 201
    url_id = created.json()["id"]

    list_resp = client.get("/api/v1/urls?search=Launch&status=active", headers=alice["headers"])
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] == 1

    bob_get = client.get(f"/api/v1/urls/{url_id}", headers=bob["headers"])
    assert bob_get.status_code == 404

    bob_del = client.delete(f"/api/v1/urls/{url_id}", headers=bob["headers"])
    assert bob_del.status_code == 404
