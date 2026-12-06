"""Security headers, CORS, config validation, and abuse report endpoint tests."""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.middleware.rate_limit import get_client_ip
from app.models.short_url import AbuseReport
from tests.conftest import register_and_login


def test_security_headers_and_cors_policy(client: TestClient):
    resp = client.get(
        "/health",
        headers={"Origin": "http://localhost:3000"},
    )
    assert resp.status_code == 200
    assert resp.headers.get("x-content-type-options") == "nosniff"
    assert resp.headers.get("x-frame-options") == "DENY"
    assert resp.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:3000"
    assert resp.headers.get("access-control-allow-credentials") == "true"

    untrusted = client.get(
        "/health",
        headers={"Origin": "https://evil.example.com"},
    )
    assert "access-control-allow-origin" not in untrusted.headers

    auth_resp = client.post("/api/v1/auth/login", json={"email": "x@example.com", "password": "bad"})
    assert auth_resp.headers.get("cache-control") == "no-store"


def test_production_config_rejects_weak_secret_and_wildcard_cors():
    with pytest.raises(ValidationError):
        Settings(APP_ENV="production", SECRET_KEY="change-me")

    with pytest.raises(ValidationError):
        Settings(CORS_ORIGINS="*")


def test_production_enforces_secure_cookies_and_trusts_cidr_proxy_headers(
    client: TestClient, monkeypatch
):
    prod_settings = Settings(
        APP_ENV="production",
        SECRET_KEY="a" * 32,
        COOKIE_SECURE=False,
    )
    assert prod_settings.COOKIE_SECURE is True
    assert prod_settings.TRUST_PROXY_HEADERS is True
    assert "172.16.0.0/12" in prod_settings.trusted_proxy_ips_set

    # Verify auth cookies carry Secure flag in production
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SECRET_KEY", "prod-test-secret-key-at-least-32-chars")
    get_settings.cache_clear()
    try:
        reg_resp = client.post(
            "/api/v1/auth/register",
            json={
                "name": "Prod Cookie User",
                "email": "prodcookie@example.com",
                "password": "StrongPassword123!",
            },
        )
        assert reg_resp.status_code == 201
        set_cookies = reg_resp.headers.get_list("set-cookie")
        assert len(set_cookies) == 2
        assert all("; Secure" in header or "; secure" in header.lower() for header in set_cookies)

        # Docker bridge IP (172.18.0.1) matches 172.16.0.0/12 CIDR and extracts rightmost real client IP
        fake_req = SimpleNamespace(
            client=SimpleNamespace(host="172.18.0.1"),
            headers={"x-forwarded-for": "198.51.100.77, 172.18.0.1"},
        )
        assert get_client_ip(fake_req) == "198.51.100.77"  # type: ignore[arg-type]

        # Direct untrusted public IP cannot spoof X-Forwarded-For
        untrusted_req = SimpleNamespace(
            client=SimpleNamespace(host="203.0.113.9"),
            headers={"x-forwarded-for": "198.51.100.77"},
        )
        assert get_client_ip(untrusted_req) == "203.0.113.9"  # type: ignore[arg-type]
    finally:
        get_settings.cache_clear()


def test_abuse_report_endpoint_persists_report(client: TestClient, db_session: Session):
    created = client.post(
        "/api/v1/urls",
        json={"original_url": "https://example.com/suspect"},
    ).json()
    code = created["short_code"]

    missing_code = client.post(
        "/api/v1/reports",
        json={"reason": "Phishing link targeting users"},
    )
    assert missing_code.status_code == 422

    unknown_code = client.post(
        "/api/v1/reports",
        json={"short_code": "nope123", "reason": "Phishing link targeting users"},
    )
    assert unknown_code.status_code == 404

    ok = client.post(
        "/api/v1/reports",
        json={
            "short_code": code,
            "reason": "Phishing link impersonating login page",
            "reporter_email": "security@example.com",
        },
    )
    assert ok.status_code == 201
    body = ok.json()
    assert body["status"] == "pending"
    assert db_session.query(AbuseReport).count() == 1


def test_csrf_protection_blocks_cross_site_cookie_mutations(client: TestClient):
    register_and_login(client, email="csrf@example.com")

    # Cross-site Origin on cookie-authenticated POST must be blocked (403)
    bad_origin = client.post(
        "/api/v1/urls",
        json={"original_url": "https://example.com/csrf-test"},
        headers={"Origin": "https://evil.example.com"},
    )
    assert bad_origin.status_code == 403

    # Sec-Fetch-Site: cross-site must also be blocked (403)
    cross_site = client.post(
        "/api/v1/auth/logout",
        headers={"Sec-Fetch-Site": "cross-site"},
    )
    assert cross_site.status_code == 403

    # Trusted frontend origin is allowed
    good_origin = client.post(
        "/api/v1/urls",
        json={"original_url": "https://example.com/csrf-ok"},
        headers={"Origin": "http://localhost:3000"},
    )
    assert good_origin.status_code == 201
