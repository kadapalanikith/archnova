from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_health_reports_ok_and_schema_version() -> None:
    client = TestClient(create_app(Settings(env="test")))
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "design_schema_version": "1.0.0"}


def test_docs_disabled_in_production() -> None:
    client = TestClient(create_app(Settings(env="production")))
    assert client.get("/docs").status_code == 404


def test_cors_allows_only_configured_origins() -> None:
    client = TestClient(create_app(Settings(env="test", cors_origins=["http://localhost:3100"])))
    allowed = client.options(
        "/api/v1/health",
        headers={"Origin": "http://localhost:3100", "Access-Control-Request-Method": "GET"},
    )
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:3100"
    denied = client.options(
        "/api/v1/health",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
    )
    assert "access-control-allow-origin" not in denied.headers
