"""Analytics calculations, CSV export, dashboard overview, and ownership tests."""

from fastapi.testclient import TestClient

from tests.conftest import register_and_login


def test_analytics_endpoints_and_ownership(client: TestClient):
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
    code = created["short_code"]
    url_id = created["id"]

    # Simulate human click and bot click
    client.get(
        f"/{code}",
        headers={
            "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) Mobile/15E148 Safari/604.1",
            "Referer": "https://www.linkedin.com/feed/",
        },
        follow_redirects=False,
    )
    client.get(
        f"/{code}",
        headers={"User-Agent": "Googlebot/2.1 (+http://www.google.com/bot.html)"},
        follow_redirects=False,
    )

    summary = client.get(f"/api/v1/urls/{url_id}/analytics?period=7d", headers=alice["headers"])
    assert summary.status_code == 200
    data = summary.json()
    assert data["total_clicks"] == 2
    assert data["human_clicks"] == 1
    assert data["bot_clicks"] == 1
    assert data["estimated_unique_visitors"] >= 1
    assert len(data["hourly"]) == 24
    assert any(item["name"] == "LinkedIn" for item in data["referrers"])

    export_resp = client.get(f"/api/v1/urls/{url_id}/analytics/export", headers=alice["headers"])
    assert export_resp.status_code == 200
    assert "text/csv" in export_resp.headers["content-type"]
    assert "LinkedIn" in export_resp.text

    dash = client.get("/api/v1/urls/dashboard", headers=alice["headers"])
    assert dash.status_code == 200
    assert dash.json()["total_links"] == 1
    assert dash.json()["total_clicks"] == 2

    campaigns = client.get("/api/v1/urls/campaigns", headers=alice["headers"])
    assert campaigns.status_code == 200
    assert len(campaigns.json()) == 1
    assert campaigns.json()[0]["utm_campaign"] == "spring_2026"

    # Ownership enforcement: Bob cannot view Alice's analytics (404, not 403)
    bob_analytics = client.get(f"/api/v1/urls/{url_id}/analytics", headers=bob["headers"])
    assert bob_analytics.status_code == 404
