"""Generation API: HTTP contract (engine behaviour is in tests/generation)."""

from typing import Any

from fastapi.testclient import TestClient

from tests.conftest import AuthedUser
from tests.geometry.builders import site

API = "/api/v1"
FLOORS = [
    {"level": 0, "name": "Ground", "heightMm": 3000},
    {"level": 1, "name": "First", "heightMm": 3000},
]


def post(client: TestClient, user: AuthedUser | None, body: Any) -> Any:
    headers = user.headers if user else {}
    return client.post(f"{API}/generation/normalize", json=body, headers=headers)


def test_normalize_returns_the_programme(client: TestClient, alice: AuthedUser) -> None:
    body = {
        "requirements": {"bedrooms": 2, "bathrooms": 2, "attachedBathrooms": 1},
        "preferences": {
            "adjacency": [
                {
                    "roomType": "kitchen",
                    "otherType": "dining",
                    "relation": "adjacent",
                    "priority": "strong",
                }
            ]
        },
        "floors": FLOORS,
        "site": site(),
    }
    response = post(client, alice, body)
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["feasible"] is True and data["generatorVersion"]
    assert [r["id"] for r in data["rooms"]][:3] == ["living-1", "dining-1", "kitchen-1"]
    assert data["relations"][0]["priority"] == "strong"
    assert data["area"]["floorAreaCapacityM2"] > 0
    assert post(client, alice, body).json() == data  # deterministic


def test_conflicts_are_a_200_with_feasible_false(client: TestClient, alice: AuthedUser) -> None:
    response = post(client, alice, {"requirements": {"staircase": "none"}, "floors": FLOORS})
    assert response.status_code == 200
    data = response.json()
    assert data["feasible"] is False
    assert (
        data["issues"][0]["code"] == "staircase.missing"
        and data["issues"][0]["severity"] == "error"
    )


def test_invalid_input_is_a_422(client: TestClient, alice: AuthedUser) -> None:
    missing_priority = {
        "requirements": {},
        "floors": FLOORS,
        "preferences": {"sizes": [{"roomType": "living", "minAreaM2": 10}]},
    }
    response = post(client, alice, missing_priority)
    assert response.status_code == 422 and response.json()["error"]["code"] == "validation_error"
    assert post(client, alice, {"requirements": {}, "floors": []}).status_code == 422


def test_requires_authentication(client: TestClient) -> None:
    assert post(client, None, {"requirements": {}, "floors": FLOORS}).status_code == 401
