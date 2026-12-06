"""Redirect, expiration, disabled state, branded HTML error pages, password protection, and QR tests."""

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.click_event import ClickEvent
from app.models.short_url import ShortUrl
from tests.conftest import register_and_login


def test_redirect_records_click_and_handles_disabled(client: TestClient, db_session: Session):
    auth = register_and_login(client, email="redir@example.com")
    created = client.post(
        "/api/v1/urls",
        json={"original_url": "https://example.com/target", "title": "Target"},
        headers=auth["headers"],
    ).json()
    code = created["short_code"]
    url_id = created["id"]

    redir = client.get(
        f"/{code}",
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0 Safari/537.36",
            "Referer": "https://www.google.com/search?q=linkpulse",
        },
        follow_redirects=False,
    )
    assert redir.status_code == 302
    assert redir.headers["location"] == "https://example.com/target"

    fetched = client.get(f"/api/v1/urls/{url_id}", headers=auth["headers"]).json()
    assert fetched["click_count"] == 1
    assert db_session.query(ClickEvent).count() == 1

    disabled = client.post(f"/api/v1/urls/{url_id}/disable", headers=auth["headers"])
    assert disabled.status_code == 200
    assert disabled.json()["is_active"] is False

    blocked = client.get(f"/{code}", follow_redirects=False)
    assert blocked.status_code == 403

    blocked_html = client.get(f"/{code}", headers={"Accept": "text/html"}, follow_redirects=False)
    assert blocked_html.status_code == 403
    assert "LinkPulse" in blocked_html.text

    enabled = client.post(f"/api/v1/urls/{url_id}/enable", headers=auth["headers"])
    assert enabled.status_code == 200
    assert enabled.json()["is_active"] is True


def test_expired_unknown_and_password_protected_links(client: TestClient, db_session: Session):
    unknown = client.get("/missing99", follow_redirects=False)
    assert unknown.status_code == 404

    unknown_html = client.get("/missing99", headers={"Accept": "text/html"}, follow_redirects=False)
    assert unknown_html.status_code == 404
    assert "Link Not Found" in unknown_html.text

    auth = register_and_login(client, email="exp@example.com")
    created = client.post(
        "/api/v1/urls",
        json={"original_url": "https://example.com/secret", "password": "opensesame"},
        headers=auth["headers"],
    ).json()
    code = created["short_code"]

    need_pw = client.get(f"/{code}", follow_redirects=False)
    assert need_pw.status_code == 401

    # Passing password in GET query string must NOT unlock the link
    query_pw = client.get(f"/{code}?password=opensesame", follow_redirects=False)
    assert query_pw.status_code == 401

    wrong_pw = client.post(f"/{code}/verify", data={"password": "wrong"}, follow_redirects=False)
    assert wrong_pw.status_code == 401

    right_pw = client.post(f"/{code}/verify", data={"password": "opensesame"}, follow_redirects=False)
    assert right_pw.status_code == 302

    # Force expiration in DB and verify HTTP 410
    record = db_session.query(ShortUrl).filter(ShortUrl.short_code == code).first()
    assert record is not None
    record.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    db_session.commit()

    expired = client.get(f"/{code}", follow_redirects=False)
    assert expired.status_code == 410

    expired_html = client.get(
        f"/{code}",
        headers={"Accept": "text/html"},
        follow_redirects=False,
    )
    assert expired_html.status_code == 410
    assert "Link Expired" in expired_html.text


def test_qr_code_generation(client: TestClient):
    auth = register_and_login(client, email="qr@example.com")
    created = client.post(
        "/api/v1/urls",
        json={"original_url": "https://example.com/qr-page"},
        headers=auth["headers"],
    ).json()

    png_resp = client.post(
        f"/api/v1/urls/{created['id']}/qr",
        json={"format": "png", "size": 256},
        headers=auth["headers"],
    )
    assert png_resp.status_code == 200
    assert png_resp.json()["data"].startswith("data:image/png;base64,")
    assert png_resp.json()["short_url"] == created["short_url"]
