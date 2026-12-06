"""Health check endpoint tests."""

from fastapi.testclient import TestClient

from app.database import get_db
from app.main import create_app


def test_health_check_ok_and_no_sensitive_details(client: TestClient):
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert "cache" in body

    serialized = resp.text.lower()
    assert "password" not in serialized
    assert "secret_key" not in serialized
    assert "postgresql" not in serialized
    assert "mysql" not in serialized


def test_health_check_degraded_when_database_unavailable():
    app = create_app()

    class _BrokenSession:
        def execute(self, *args, **kwargs):
            raise RuntimeError("database unreachable")

    def _broken_db():
        yield _BrokenSession()

    app.dependency_overrides[get_db] = _broken_db
    with TestClient(app) as broken_client:
        resp = broken_client.get("/health")

    assert resp.status_code == 503
    body = resp.json()
    assert body["status"] == "degraded"
    assert body["database"] == "unavailable"
    assert "database unreachable" not in resp.text
