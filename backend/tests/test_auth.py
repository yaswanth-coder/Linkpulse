"""Authentication, HttpOnly cookie JWT, expired token, ownership, and API key tests."""

from datetime import datetime, timedelta, timezone

import jwt
from fastapi.testclient import TestClient

from app.config import get_settings
from tests.conftest import register_and_login


def test_register_login_cookie_and_me(client: TestClient):
    auth = register_and_login(client, email="user1@example.com")
    assert auth["user"]["email"] == "user1@example.com"
    assert "password_hash" not in auth["user"]

    # Cookie issued during register/login works without Bearer header
    me_via_cookie = client.get("/api/v1/auth/me")
    assert me_via_cookie.status_code == 200
    assert me_via_cookie.json()["email"] == "user1@example.com"

    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "user1@example.com", "password": "SecurePass123"},
    )
    assert login_resp.status_code == 200
    assert login_resp.json()["access_token"]
    assert "access_token" in login_resp.cookies


def test_duplicate_email_and_invalid_login(client: TestClient):
    register_and_login(client, email="dup@example.com")

    dup_resp = client.post(
        "/api/v1/auth/register",
        json={"name": "Another", "email": "dup@example.com", "password": "SecurePass123"},
    )
    assert dup_resp.status_code == 409

    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "dup@example.com", "password": "WrongPassword1"},
    )
    assert bad_login.status_code == 401


def test_expired_access_token_rejected(client: TestClient):
    auth = register_and_login(client, email="expired_tok@example.com")
    settings = get_settings()
    expired_payload = {
        "sub": auth["user"]["id"],
        "role": "user",
        "type": "access",
        "iat": int((datetime.now(timezone.utc) - timedelta(hours=2)).timestamp()),
        "exp": int((datetime.now(timezone.utc) - timedelta(minutes=5)).timestamp()),
    }
    expired_token = jwt.encode(expired_payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)

    client.cookies.clear()
    resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_token}"})
    assert resp.status_code == 401


def test_created_link_attached_to_user_and_cross_user_returns_404(client: TestClient):
    alice = register_and_login(client, email="alice_owner@example.com")
    bob = register_and_login(client, email="bob_other@example.com")

    created = client.post(
        "/api/v1/urls",
        json={"original_url": "https://example.com/private-link"},
        headers=alice["headers"],
    )
    assert created.status_code == 201
    data = created.json()
    assert data["user_id"] == alice["user"]["id"]

    url_id = data["id"]
    for method, path in [
        ("GET", f"/api/v1/urls/{url_id}"),
        ("PATCH", f"/api/v1/urls/{url_id}"),
        ("DELETE", f"/api/v1/urls/{url_id}"),
        ("POST", f"/api/v1/urls/{url_id}/disable"),
        ("POST", f"/api/v1/urls/{url_id}/enable"),
    ]:
        kwargs = {"json": {"title": "Hijack"}} if method == "PATCH" else {}
        resp = client.request(method, path, headers=bob["headers"], **kwargs)
        assert resp.status_code == 404


def test_refresh_rotation_and_logout(client: TestClient):
    register_and_login(client, email="rotate@example.com")
    refresh_resp = client.post("/api/v1/auth/refresh")
    assert refresh_resp.status_code == 200
    assert refresh_resp.json()["access_token"]

    logout_resp = client.post("/api/v1/auth/logout")
    assert logout_resp.status_code == 200

    after_logout = client.post("/api/v1/auth/refresh")
    assert after_logout.status_code == 401


def test_api_key_lifecycle_and_password_change(client: TestClient):
    auth = register_and_login(client, email="keys@example.com")

    key_resp = client.post(
        "/api/v1/auth/api-keys",
        json={"name": "CI Key"},
        headers=auth["headers"],
    )
    assert key_resp.status_code == 201
    raw_key = key_resp.json()["raw_key"]
    key_id = key_resp.json()["id"]

    me_via_key = client.get("/api/v1/auth/me", headers={"X-API-Key": raw_key})
    assert me_via_key.status_code == 200

    revoke_resp = client.delete(f"/api/v1/auth/api-keys/{key_id}", headers=auth["headers"])
    assert revoke_resp.status_code == 200
    assert revoke_resp.json()["revoked_at"] is not None

    revoked_attempt = client.get("/api/v1/auth/me", headers={"X-API-Key": raw_key})
    assert revoked_attempt.status_code == 401

    pwd_resp = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "SecurePass123", "new_password": "NewSecurePass456"},
        headers=auth["headers"],
    )
    assert pwd_resp.status_code == 200

    relogin = client.post(
        "/api/v1/auth/login",
        json={"email": "keys@example.com", "password": "NewSecurePass456"},
    )
    assert relogin.status_code == 200
