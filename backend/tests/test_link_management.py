"""Link management CRUD, pagination boundaries, filtering, sorting, and QR code tests."""

import uuid
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.short_url import ShortUrl
from tests.conftest import register_and_login


def test_list_urls_pagination_boundaries_and_sorting(client: TestClient):
    auth = register_and_login(client, email="paging@example.com")

    titles = ["Alpha", "Beta", "Gamma", "Delta", "Epsilon"]
    created_ids = []
    for title in titles:
        resp = client.post(
            "/api/v1/urls",
            json={"original_url": f"https://example.com/{title.lower()}", "title": title},
            headers=auth["headers"],
        )
        assert resp.status_code == 201
        created_ids.append(resp.json()["id"])

    # Page 1, page_size 2 -> 2 items, total 5, total_pages 3
    p1 = client.get("/api/v1/urls?page=1&page_size=2&sort_by=title&sort_order=asc", headers=auth["headers"])
    assert p1.status_code == 200
    b1 = p1.json()
    assert b1["total"] == 5
    assert b1["total_pages"] == 3
    assert [i["title"] for i in b1["items"]] == ["Alpha", "Beta"]

    # Last page -> 1 item
    p3 = client.get("/api/v1/urls?page=3&page_size=2&sort_by=title&sort_order=asc", headers=auth["headers"])
    assert p3.status_code == 200
    assert [i["title"] for i in p3.json()["items"]] == ["Gamma"]

    # Past-end page -> empty items, metadata preserved
    p4 = client.get("/api/v1/urls?page=4&page_size=2", headers=auth["headers"])
    assert p4.status_code == 200
    assert p4.json()["items"] == []
    assert p4.json()["total"] == 5

    # Invalid pagination bounds
    assert client.get("/api/v1/urls?page=0", headers=auth["headers"]).status_code == 422
    assert client.get("/api/v1/urls?page_size=101", headers=auth["headers"]).status_code == 422


def test_list_urls_search_status_and_date_filters(client: TestClient, db_session: Session):
    auth = register_and_login(client, email="filters@example.com")

    active_link = client.post(
        "/api/v1/urls",
        json={"original_url": "https://example.com/active", "title": "Active Campaign"},
        headers=auth["headers"],
    ).json()
    disabled_link = client.post(
        "/api/v1/urls",
        json={"original_url": "https://example.com/disabled", "title": "Paused Campaign"},
        headers=auth["headers"],
    ).json()
    expired_link = client.post(
        "/api/v1/urls",
        json={"original_url": "https://example.com/expired", "title": "Old Promo"},
        headers=auth["headers"],
    ).json()

    client.post(f"/api/v1/urls/{disabled_link['id']}/disable", headers=auth["headers"])
    exp_row = db_session.query(ShortUrl).filter(ShortUrl.id == uuid.UUID(expired_link["id"])).first()
    assert exp_row is not None
    exp_row.expires_at = datetime.now(timezone.utc) - timedelta(days=1)
    db_session.commit()

    assert client.get("/api/v1/urls?status=active", headers=auth["headers"]).json()["total"] == 1
    assert client.get("/api/v1/urls?status=disabled", headers=auth["headers"]).json()["total"] == 1
    assert client.get("/api/v1/urls?status=expired", headers=auth["headers"]).json()["total"] == 1
    assert client.get("/api/v1/urls?search=Paused", headers=auth["headers"]).json()["total"] == 1

    now = datetime.now(timezone.utc)
    future = (now + timedelta(days=2)).isoformat()
    past = (now - timedelta(days=2)).isoformat()
    date_ok = client.get(
        "/api/v1/urls",
        params={"created_from": past, "created_to": future},
        headers=auth["headers"],
    )
    assert date_ok.status_code == 200
    assert date_ok.json()["total"] == 3

    date_bad = client.get(
        "/api/v1/urls",
        params={"created_from": future, "created_to": past},
        headers=auth["headers"],
    )
    assert date_bad.status_code == 422
    assert active_link["id"]


def test_crud_enable_disable_and_qr_endpoints(client: TestClient):
    alice = register_and_login(client, email="crud_alice@example.com")
    bob = register_and_login(client, email="crud_bob@example.com")

    created = client.post(
        "/api/v1/urls",
        json={"original_url": "https://example.com/initial", "title": "Initial"},
        headers=alice["headers"],
    ).json()
    url_id = created["id"]

    fetched = client.get(f"/api/v1/urls/{url_id}", headers=alice["headers"])
    assert fetched.status_code == 200
    assert fetched.json()["title"] == "Initial"

    updated = client.patch(
        f"/api/v1/urls/{url_id}",
        json={"title": "Updated", "original_url": "https://example.com/updated", "custom_alias": "updated-slug"},
        headers=alice["headers"],
    )
    assert updated.status_code == 200
    assert updated.json()["short_code"] == "updated-slug"
    assert updated.json()["original_url"] == "https://example.com/updated"

    disabled = client.post(f"/api/v1/urls/{url_id}/disable", headers=alice["headers"])
    assert disabled.status_code == 200
    assert disabled.json()["is_active"] is False

    enabled = client.post(f"/api/v1/urls/{url_id}/enable", headers=alice["headers"])
    assert enabled.status_code == 200
    assert enabled.json()["is_active"] is True

    qr_png = client.post(
        f"/api/v1/urls/{url_id}/qr",
        json={"format": "png", "size": 256},
        headers=alice["headers"],
    )
    assert qr_png.status_code == 200
    assert qr_png.json()["short_url"].endswith("/updated-slug")
    assert qr_png.json()["data"].startswith("data:image/png;base64,")

    qr_svg = client.post(
        f"/api/v1/urls/{url_id}/qr",
        json={"format": "svg", "size": 256},
        headers=alice["headers"],
    )
    assert qr_svg.status_code == 200
    assert "<svg" in qr_svg.json()["data"]

    assert client.post(f"/api/v1/urls/{url_id}/qr", headers=bob["headers"]).status_code == 404

    deleted = client.delete(f"/api/v1/urls/{url_id}", headers=alice["headers"])
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/urls/{url_id}", headers=alice["headers"]).status_code == 404
