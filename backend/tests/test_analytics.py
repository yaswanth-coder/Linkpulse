"""Analytics SQL aggregation, streamed CSV export, date ranges, UA/GeoIP/referrer, and ownership tests."""

import uuid
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.click_event import ClickEvent
from app.services.redirect_service import normalize_referrer
from app.utils.geo import clear_geo_cache, lookup_geo
from app.utils.user_agent import parse_user_agent_header
from tests.conftest import register_and_login


def test_user_agent_geo_and_referrer_helpers():
    assert normalize_referrer(None) == "Direct"
    assert normalize_referrer("https://www.google.com/search?q=linkpulse") == "Google"
    assert normalize_referrer("https://l.instagram.com/") == "Instagram"
    assert normalize_referrer("https://m.facebook.com/post") == "Facebook"
    assert normalize_referrer("https://www.linkedin.com/feed/") == "LinkedIn"
    assert normalize_referrer("https://wa.me/12345") == "WhatsApp"
    assert normalize_referrer("https://news.ycombinator.com/") == "Other"

    mobile_ua = parse_user_agent_header(
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1"
    )
    assert mobile_ua.device_type == "Mobile"
    assert mobile_ua.is_bot is False

    bot_ua = parse_user_agent_header("Googlebot/2.1 (+http://www.google.com/bot.html)")
    assert bot_ua.is_bot is True

    # Local/private IP and missing GeoIP DB gracefully return Unknown when offline
    assert lookup_geo("127.0.0.1") == ("Unknown", "Unknown")
    assert lookup_geo("8.8.8.8") == ("Unknown", "Unknown")


def test_geo_http_fallback_local_dev_and_proxy_headers(monkeypatch):
    class _FakeResp:
        def __init__(self, status_code: int, payload: dict):
            self.status_code = status_code
            self._payload = payload

        def json(self) -> dict:
            return self._payload

    calls = []

    def _fake_get(url: str, timeout: float = 1.5):
        calls.append(url)
        if url.endswith("/8.8.8.8"):
            return _FakeResp(200, {"success": True, "country": "United States", "city": "Ashburn"})
        if url.rstrip("/") == "https://ipwho.is":
            return _FakeResp(200, {"success": True, "country": "India", "city": "Hyderabad"})
        return _FakeResp(500, {})

    monkeypatch.setattr("app.utils.geo.httpx.get", _fake_get)

    clear_geo_cache()
    monkeypatch.setenv("GEOIP_HTTP_FALLBACK", "true")
    monkeypatch.setenv("GEOIP_RESOLVE_LOCAL_HOST", "true")
    monkeypatch.setenv("APP_ENV", "development")
    get_settings.cache_clear()
    try:
        assert lookup_geo("8.8.8.8") == ("United States", "Ashburn")
        # Second call hits TTL cache rather than repeating HTTP request
        assert lookup_geo("8.8.8.8") == ("United States", "Ashburn")
        assert calls.count("https://ipwho.is/8.8.8.8") == 1

        # Local loopback resolves developer's host egress location in development
        assert lookup_geo("127.0.0.1") == ("India", "Hyderabad")

        # Trusted proxy headers resolve cleanly without hitting external HTTP API
        assert lookup_geo(
            "203.0.113.5", headers={"cf-ipcountry": "IN", "cf-ipcity": "Hyderabad"}
        ) == ("India", "Hyderabad")

        # Production never resolves local/private IP to host egress location
        monkeypatch.setenv("APP_ENV", "production")
        get_settings.cache_clear()
        assert lookup_geo("127.0.0.1") == ("Unknown", "Unknown")
    finally:
        clear_geo_cache()
        get_settings.cache_clear()


def test_seeded_analytics_calculations_endpoints_and_streamed_export(
    client: TestClient, db_session: Session
):
    alice = register_and_login(client, email="analytics_alice@example.com")
    bob = register_and_login(client, email="analytics_bob@example.com")

    created = client.post(
        "/api/v1/urls",
        json={
            "original_url": "https://example.com/campaign",
            "title": "Spring Campaign",
            "utm_source": "linkedin",
            "utm_medium": "social",
            "utm_campaign": "spring_2026",
        },
        headers=alice["headers"],
    ).json()
    url_id = uuid.UUID(created["id"])

    now = datetime.now(timezone.utc)
    seeded = [
        # Within 24h: 2 clicks (same visitor hash -> 1 unique, 1 human)
        ClickEvent(
            short_url_id=url_id,
            clicked_at=now - timedelta(hours=2),
            country="United States",
            city="New York",
            device_type="Desktop",
            browser="Chrome",
            operating_system="Windows",
            referrer="Google",
            visitor_hash="v1",
            is_bot=False,
        ),
        ClickEvent(
            short_url_id=url_id,
            clicked_at=now - timedelta(hours=2),
            country="United States",
            city="New York",
            device_type="Desktop",
            browser="Chrome",
            operating_system="Windows",
            referrer="Google",
            visitor_hash="v1",
            is_bot=False,
        ),
        # Within 7d (3 days ago): Mobile + Instagram + India + distinct visitor v2
        ClickEvent(
            short_url_id=url_id,
            clicked_at=now - timedelta(days=3),
            country="India",
            city="Hyderabad",
            device_type="Mobile",
            browser="Safari",
            operating_system="iOS",
            referrer="Instagram",
            visitor_hash="v2",
            is_bot=False,
        ),
        # Within 30d (20 days ago): Bot click + LinkedIn + Unknown country
        ClickEvent(
            short_url_id=url_id,
            clicked_at=now - timedelta(days=20),
            country="Unknown",
            city="Unknown",
            device_type="Unknown",
            browser="Unknown",
            operating_system="Unknown",
            referrer="LinkedIn",
            visitor_hash="v3",
            is_bot=True,
        ),
        # Within 90d (60 days ago): Direct + Tablet + Firefox
        ClickEvent(
            short_url_id=url_id,
            clicked_at=now - timedelta(days=60),
            country="Germany",
            city="Berlin",
            device_type="Tablet",
            browser="Firefox",
            operating_system="Android",
            referrer="Direct",
            visitor_hash="v4",
            is_bot=False,
        ),
    ]
    db_session.add_all(seeded)
    db_session.commit()

    # Full summary (all 5 clicks: 4 human, 1 bot, 4 unique visitors)
    summary = client.get(f"/api/v1/urls/{url_id}/analytics", headers=alice["headers"])
    assert summary.status_code == 200
    data = summary.json()
    assert data["total_clicks"] == 5
    assert data["human_clicks"] == 4
    assert data["bot_clicks"] == 1
    assert data["estimated_unique_visitors"] == 4
    assert len(data["hourly"]) == 24
    assert sum(h["clicks"] for h in data["hourly"]) == 5

    # Range filter checks
    assert client.get(f"/api/v1/urls/{url_id}/analytics?period=24h", headers=alice["headers"]).json()["total_clicks"] == 2
    assert client.get(f"/api/v1/urls/{url_id}/analytics?period=7d", headers=alice["headers"]).json()["total_clicks"] == 3
    assert client.get(f"/api/v1/urls/{url_id}/analytics?period=30d", headers=alice["headers"]).json()["total_clicks"] == 4
    assert client.get(f"/api/v1/urls/{url_id}/analytics?period=90d", headers=alice["headers"]).json()["total_clicks"] == 5

    # Custom date range (captures only the 3-day-old click)
    custom_start = (now - timedelta(days=5)).isoformat()
    custom_end = (now - timedelta(days=1)).isoformat()
    custom = client.get(
        f"/api/v1/urls/{url_id}/analytics",
        params={"start_date": custom_start, "end_date": custom_end},
        headers=alice["headers"],
    )
    assert custom.status_code == 200
    assert custom.json()["total_clicks"] == 1

    # Invalid custom range -> 422
    bad_custom = client.get(
        f"/api/v1/urls/{url_id}/analytics",
        params={"start_date": custom_end, "end_date": custom_start},
        headers=alice["headers"],
    )
    assert bad_custom.status_code == 422

    # Dedicated sub-endpoints
    daily = client.get(f"/api/v1/urls/{url_id}/analytics/daily", headers=alice["headers"])
    assert daily.status_code == 200
    assert sum(item["clicks"] for item in daily.json()) == 5

    hourly = client.get(f"/api/v1/urls/{url_id}/analytics/hourly", headers=alice["headers"])
    assert hourly.status_code == 200
    assert len(hourly.json()) == 24

    devices = client.get(f"/api/v1/urls/{url_id}/analytics/devices", headers=alice["headers"]).json()
    assert {d["name"]: d["clicks"] for d in devices} == {"Desktop": 2, "Mobile": 1, "Tablet": 1, "Unknown": 1}

    browsers = client.get(f"/api/v1/urls/{url_id}/analytics/browsers", headers=alice["headers"]).json()
    assert {b["name"]: b["clicks"] for b in browsers}["Chrome"] == 2

    referrers = client.get(f"/api/v1/urls/{url_id}/analytics/referrers", headers=alice["headers"]).json()
    assert {r["name"]: r["clicks"] for r in referrers}["Google"] == 2

    countries = client.get(f"/api/v1/urls/{url_id}/analytics/countries", headers=alice["headers"]).json()
    assert {c["name"]: c["clicks"] for c in countries}["United States"] == 2

    cities = client.get(f"/api/v1/urls/{url_id}/analytics/cities", headers=alice["headers"]).json()
    assert any(c["country"] == "United States" and c["city"] == "New York" and c["clicks"] == 2 for c in cities)

    dashboard = client.get("/api/v1/urls/dashboard?period=90d", headers=alice["headers"])
    assert dashboard.status_code == 200
    dash_data = dashboard.json()
    assert {c["name"]: c["clicks"] for c in dash_data["countries"]}["United States"] == 2
    assert any(c["city"] == "New York" and c["country"] == "United States" for c in dash_data["cities"])

    # Streamed CSV export
    export_resp = client.get(f"/api/v1/urls/{url_id}/analytics/export", headers=alice["headers"])
    assert export_resp.status_code == 200
    assert "text/csv" in export_resp.headers["content-type"]
    lines = [line for line in export_resp.text.strip().splitlines() if line]
    assert len(lines) == 6  # header + 5 seeded rows

    # Ownership enforcement: Bob cannot view Alice's analytics (404)
    assert client.get(f"/api/v1/urls/{url_id}/analytics", headers=bob["headers"]).status_code == 404
    assert client.get(f"/api/v1/urls/{url_id}/analytics/export", headers=bob["headers"]).status_code == 404
