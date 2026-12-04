"""Every error uses the same JSON shape."""

from typing import Any

from fastapi.testclient import TestClient

from tests.conftest import AuthedUser

API = "/api/v1"


def _assert_error_shape(body: dict[str, Any], code: str) -> None:
    assert set(body) == {"error"}
    error: dict[str, Any] = body["error"]
    assert set(error) == {"code", "message", "details"}
    assert error["code"] == code


def test_unknown_route(client: TestClient) -> None:
    response = client.get(f"{API}/does-not-exist")
    assert response.status_code == 404
    _assert_error_shape(response.json(), "not_found")


def test_wrong_method(client: TestClient) -> None:
    response = client.delete(f"{API}/health")
    assert response.status_code == 405
    _assert_error_shape(response.json(), "method_not_allowed")


def test_malformed_json(client: TestClient, alice: AuthedUser) -> None:
    response = client.post(
        f"{API}/projects",
        content=b"{not json",
        headers={**alice.headers, "Content-Type": "application/json"},
    )
    assert response.status_code == 422
    _assert_error_shape(response.json(), "validation_error")


def test_validation_error_details(client: TestClient, alice: AuthedUser) -> None:
    response = client.post(f"{API}/projects", json={}, headers=alice.headers)
    assert response.status_code == 422
    body = response.json()
    _assert_error_shape(body, "validation_error")
    assert body["error"]["details"] == [
        {"loc": ["body", "name"], "message": "Field required", "type": "missing"}
    ]


def test_oversized_body_rejected(client: TestClient, alice: AuthedUser) -> None:
    big = {"name": "x", "description": "y" * (600 * 1024)}  # limit is 512 KiB in tests
    response = client.post(f"{API}/projects", json=big, headers=alice.headers)
    assert response.status_code == 413
    _assert_error_shape(response.json(), "payload_too_large")


def test_oversized_chunked_body_rejected(client: TestClient, alice: AuthedUser) -> None:
    def chunks():
        for _ in range(10):
            yield b"x" * (100 * 1024)

    response = client.post(
        f"{API}/projects",
        content=chunks(),
        headers={**alice.headers, "Content-Type": "application/json"},
    )
    assert response.status_code == 413
