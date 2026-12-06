"""Tests for admin RBAC, abuse moderation, user management, and password-protected link updates."""

from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.orm import Session

from app.models.user import User
from tests.conftest import register_and_login


def test_admin_endpoints_require_admin_role_and_moderate_reports(
    client: TestClient, db_session: Session
):
    regular = register_and_login(client, email="regular@example.com")
    admin_auth = register_and_login(client, email="admin@example.com", name="Admin User")

    # Promote admin@example.com in DB
    admin_user = db_session.query(User).filter(User.email == "admin@example.com").first()
    assert admin_user is not None
    admin_user.role = "admin"
    db_session.commit()

    # Non-admin must receive 403 on all admin routes
    assert client.get("/api/v1/admin/stats", headers=regular["headers"]).status_code == 403
    assert client.get("/api/v1/admin/reports", headers=regular["headers"]).status_code == 403
    assert client.get("/api/v1/admin/users", headers=regular["headers"]).status_code == 403

    # Regular user creates a link and someone reports it
    created = client.post(
        "/api/v1/urls",
        json={"original_url": "https://example.com/abuse-target"},
        headers=regular["headers"],
    ).json()
    report = client.post(
        "/api/v1/reports",
        json={"short_code": created["short_code"], "reason": "Malicious phishing page"},
    ).json()

    stats = client.get("/api/v1/admin/stats", headers=admin_auth["headers"])
    assert stats.status_code == 200
    assert stats.json()["total_users"] == 2
    assert stats.json()["pending_reports"] == 1

    resolved = client.post(
        f"/api/v1/admin/reports/{report['id']}/resolve?disable_link=true",
        headers=admin_auth["headers"],
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"

    # Link should now be disabled (403 on redirect)
    assert client.get(f"/{created['short_code']}", follow_redirects=False).status_code == 403

    # Admin can toggle non-admin user active status
    toggled = client.post(
        f"/api/v1/admin/users/{regular['user']['id']}/toggle",
        headers=admin_auth["headers"],
    )
    assert toggled.status_code == 200
    assert toggled.json()["is_active"] is False


def test_password_protected_link_html_verify_and_password_update(client: TestClient):
    auth = register_and_login(client, email="pw_edit@example.com")
    created = client.post(
        "/api/v1/urls",
        json={"original_url": "https://example.com/vault", "password": "firstpass"},
        headers=auth["headers"],
    ).json()
    code = created["short_code"]
    url_id = created["id"]
    assert created["has_password"] is True

    # Browser HTML prompt rendered when Accept: text/html
    prompt = client.get(f"/{code}", headers={"Accept": "text/html"}, follow_redirects=False)
    assert prompt.status_code == 401
    assert "Password Protected Link" in prompt.text

    # Form POST /{code}/verify redirects on valid password
    unlock = client.post(
        f"/{code}/verify",
        data={"password": "firstpass"},
        follow_redirects=False,
    )
    assert unlock.status_code == 302
    assert unlock.headers["location"] == "https://example.com/vault"

    # Update password via PATCH, then clear password
    updated = client.patch(
        f"/api/v1/urls/{url_id}",
        json={"password": "secondpass"},
        headers=auth["headers"],
    )
    assert updated.status_code == 200
    assert client.post(f"/{code}/verify", data={"password": "firstpass"}, follow_redirects=False).status_code == 401
    assert client.post(f"/{code}/verify", data={"password": "secondpass"}, follow_redirects=False).status_code == 302

    cleared = client.patch(
        f"/api/v1/urls/{url_id}",
        json={"clear_password": True},
        headers=auth["headers"],
    )
    assert cleared.status_code == 200
    assert cleared.json()["has_password"] is False
    assert client.get(f"/{code}", follow_redirects=False).status_code == 302


def test_admin_reports_avoids_n_plus_one_and_dashboard_aggregates_without_cap(
    client: TestClient, db_session: Session
):
    admin_auth = register_and_login(client, email="admin_perf@example.com", name="Admin")
    admin_user = db_session.query(User).filter(User.email == "admin_perf@example.com").first()
    assert admin_user is not None
    admin_user.role = "admin"
    db_session.commit()

    # Create 6 links and report 3 of them
    links = []
    for i in range(6):
        created = client.post(
            "/api/v1/urls",
            json={"original_url": f"https://example.com/item-{i}", "title": f"Item {i}"},
            headers=admin_auth["headers"],
        ).json()
        links.append(created)
        if i < 3:
            client.post(
                "/api/v1/reports",
                json={"short_code": created["short_code"], "reason": f"Abuse report {i}"},
            )

    # Trigger clicks across multiple links including the 6th
    client.get(f"/{links[5]['short_code']}", follow_redirects=False)
    client.get(f"/{links[0]['short_code']}", follow_redirects=False)

    dash = client.get("/api/v1/urls/dashboard", headers=admin_auth["headers"])
    assert dash.status_code == 200
    assert dash.json()["total_links"] == 6
    assert dash.json()["total_clicks"] == 2

    # Count SQL statements executed during GET /api/v1/admin/reports (should be constant, not N+1)
    queries = []

    def _count_queries(conn, cursor, statement, parameters, context, executemany):
        if statement.lstrip().upper().startswith("SELECT"):
            queries.append(statement)

    engine = db_session.get_bind()
    event.listen(engine, "before_cursor_execute", _count_queries)
    try:
        reports_resp = client.get("/api/v1/admin/reports", headers=admin_auth["headers"])
    finally:
        event.remove(engine, "before_cursor_execute", _count_queries)

    assert reports_resp.status_code == 200
    assert len(reports_resp.json()) == 3
    # 1 query for user lookup + 1 joinedload query for reports + short_urls (<= 3 selects)
    assert len(queries) <= 3
