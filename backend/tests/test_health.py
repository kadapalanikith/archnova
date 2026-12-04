from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_health_reports_ok_and_schema_version() -> None:
    client = TestClient(create_app(Settings(env="test", database_url=None)))
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "designSchemaVersion": "1.0.0"}


def test_readiness_checks_database(client: TestClient) -> None:
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_readiness_without_database_is_503() -> None:
    client = TestClient(create_app(Settings(env="test", database_url=None)))
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "database_not_configured"


def test_docs_disabled_in_production() -> None:
    settings = Settings(
        env="production",
        jwt_secret="p" * 40,  # pyright: ignore[reportArgumentType]
        database_url="postgresql+psycopg://u:p@127.0.0.1:1/x",
    )
    client = TestClient(create_app(settings))
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404


def test_cors_allows_only_configured_origins() -> None:
    settings = Settings(env="test", database_url=None, cors_origins=["http://localhost:3100"])
    client = TestClient(create_app(settings))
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
