"""Building requirements (the brief), and project search and sorting."""

from typing import Any

from fastapi.testclient import TestClient

from tests.conftest import AuthedUser, create_project

API = "/api/v1"

BRIEF: dict[str, Any] = {
    "bedrooms": 3,
    "bathrooms": 3,
    "attachedBathrooms": 2,
    "kitchen": {"count": 1, "style": "open"},
    "livingRooms": 1,
    "dining": "with_kitchen",
    "parking": {"cars": 2, "twoWheelers": 1, "covered": True},
    "balconies": 2,
    "staircase": "internal",
    "additionalRooms": [{"type": "pooja", "count": 1}, {"type": "study", "count": 1}],
    "customRooms": [{"name": "Home gym", "count": 1, "approxAreaSqm": 12}],
    "notes": "Elderly parents: one bedroom on the ground floor.",
}


def _put(client: TestClient, user: AuthedUser, pid: str, brief: dict[str, Any]) -> Any:
    return client.put(
        f"{API}/projects/{pid}/requirements", json={"requirements": brief}, headers=user.headers
    )


def test_requirements_not_set_is_404_with_code(client: TestClient, alice: AuthedUser) -> None:
    pid = create_project(client, alice)["id"]
    response = client.get(f"{API}/projects/{pid}/requirements", headers=alice.headers)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "requirements_not_set"


def test_put_and_get_requirements_round_trip(client: TestClient, alice: AuthedUser) -> None:
    pid = create_project(client, alice)["id"]
    response = _put(client, alice, pid, BRIEF)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["requirements"] == BRIEF
    assert "updatedAt" in body
    fetched = client.get(f"{API}/projects/{pid}/requirements", headers=alice.headers).json()
    assert fetched == body
    project = client.get(f"{API}/projects/{pid}", headers=alice.headers).json()
    assert project["hasRequirements"] is True


def test_requirements_defaults_are_filled_in(client: TestClient, alice: AuthedUser) -> None:
    pid = create_project(client, alice)["id"]
    stored = _put(client, alice, pid, {"bedrooms": 1, "attachedBathrooms": 0}).json()
    req = stored["requirements"]
    assert req["bedrooms"] == 1 and req["bathrooms"] == 2
    assert req["kitchen"] == {"count": 1, "style": "closed"}
    assert req["additionalRooms"] == [] and req["notes"] == ""


def test_put_replaces_previous_requirements(client: TestClient, alice: AuthedUser) -> None:
    pid = create_project(client, alice)["id"]
    _put(client, alice, pid, BRIEF)
    replaced = _put(client, alice, pid, {"bedrooms": 1, "bathrooms": 1, "attachedBathrooms": 0})
    assert replaced.json()["requirements"]["customRooms"] == []


def test_requirements_validation(client: TestClient, alice: AuthedUser) -> None:
    pid = create_project(client, alice)["id"]
    bad: list[dict[str, Any]] = [
        {"bedrooms": -1},
        {"bedrooms": 21},
        {"bathrooms": 1, "attachedBathrooms": 2},
        {"bedrooms": 0, "bathrooms": 1, "attachedBathrooms": 1},
        {"kitchen": {"style": "galley"}},
        {"additionalRooms": [{"type": "kitchen"}]},
        {"additionalRooms": [{"type": "study"}, {"type": "study"}]},
        {"customRooms": [{"name": "   "}]},
        {"notes": "x" * 4001},
        {"unknownField": 1},
    ]
    for brief in bad:
        response = _put(client, alice, pid, brief)
        assert response.status_code == 422, (brief, response.text)
    assert (
        client.get(f"{API}/projects/{pid}/requirements", headers=alice.headers).status_code == 404
    )


def test_saving_requirements_touches_project(client: TestClient, alice: AuthedUser) -> None:
    first = create_project(client, alice, "First")
    create_project(client, alice, "Second")
    _put(client, alice, first["id"], BRIEF)
    items = client.get(f"{API}/projects", headers=alice.headers).json()["items"]
    assert items[0]["id"] == first["id"]


def test_duplicate_copies_requirements(client: TestClient, alice: AuthedUser) -> None:
    pid = create_project(client, alice)["id"]
    _put(client, alice, pid, BRIEF)
    copy = client.post(f"{API}/projects/{pid}/duplicate", json={}, headers=alice.headers).json()
    assert copy["hasRequirements"] is True
    copied = client.get(f"{API}/projects/{copy['id']}/requirements", headers=alice.headers).json()
    assert copied["requirements"] == BRIEF
    # Independent: changing the copy leaves the original alone.
    _put(client, alice, copy["id"], {"bedrooms": 1, "attachedBathrooms": 0})
    original = client.get(f"{API}/projects/{pid}/requirements", headers=alice.headers).json()
    assert original["requirements"]["bedrooms"] == 3


# --- search and sort -------------------------------------------------------------


def _names(client: TestClient, user: AuthedUser, query: str) -> list[str]:
    page = client.get(f"{API}/projects{query}", headers=user.headers).json()
    return [p["name"] for p in page["items"]]


def test_search_matches_name_and_description_case_insensitively(
    client: TestClient, alice: AuthedUser
) -> None:
    create_project(client, alice, "Lake House")
    create_project(client, alice, "City flat")
    client.post(
        f"{API}/projects",
        json={"name": "Farm", "description": "Near the lake"},
        headers=alice.headers,
    )
    assert sorted(_names(client, alice, "?q=LAKE")) == ["Farm", "Lake House"]
    page = client.get(f"{API}/projects?q=lake", headers=alice.headers).json()
    assert page["total"] == 2
    assert _names(client, alice, "?q=nothing") == []


def test_search_treats_wildcards_literally(client: TestClient, alice: AuthedUser) -> None:
    create_project(client, alice, "100% done")
    create_project(client, alice, "1000 sq ft")
    create_project(client, alice, "a_b")
    create_project(client, alice, "axb")
    assert _names(client, alice, "?q=100%25") == ["100% done"]
    assert _names(client, alice, "?q=a_b") == ["a_b"]


def test_search_combines_with_status(client: TestClient, alice: AuthedUser) -> None:
    keep = create_project(client, alice, "House A")
    create_project(client, alice, "House B")
    client.patch(f"{API}/projects/{keep['id']}", json={"status": "archived"}, headers=alice.headers)
    assert _names(client, alice, "?q=house&status=archived") == ["House A"]


def test_search_never_shows_other_users_projects(
    client: TestClient, alice: AuthedUser, bob: AuthedUser
) -> None:
    create_project(client, alice, "Shared name")
    assert _names(client, bob, "?q=shared") == []


def test_sort_orders(client: TestClient, alice: AuthedUser) -> None:
    b = create_project(client, alice, "banana")
    create_project(client, alice, "Apple")
    create_project(client, alice, "cherry")
    assert _names(client, alice, "?sort=name") == ["Apple", "banana", "cherry"]
    assert _names(client, alice, "?sort=created") == ["cherry", "Apple", "banana"]
    client.patch(f"{API}/projects/{b['id']}", json={"description": "x"}, headers=alice.headers)
    assert _names(client, alice, "?sort=updated")[0] == "banana"
    assert client.get(f"{API}/projects?sort=size", headers=alice.headers).status_code == 422
    assert client.get(f"{API}/projects?q={'x' * 121}", headers=alice.headers).status_code == 422
