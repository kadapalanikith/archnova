"""Project CRUD, site and floor programme."""

from typing import Any

from fastapi.testclient import TestClient

from tests.conftest import AuthedUser, create_project, save_version

API = "/api/v1"

SITE: dict[str, Any] = {
    "site": {
        "boundary": [
            {"x": 0, "y": 0},
            {"x": 9000, "y": 0},
            {"x": 9000, "y": 15000},
            {"x": 0, "y": 15000},
        ],
        "northAngleDeg": 0,
        "roads": [{"edgeIndex": 0, "widthMm": 9000}],
        "setbacks": {"defaultMm": 1000, "perEdge": [{"edgeIndex": 0, "distanceMm": 3000}]},
    },
    "constraints": {"maxFloors": 2},
}

FLOORS = {
    "floors": [
        {"level": 1, "name": "First floor", "heightMm": 3000},
        {"level": 0, "name": "Ground floor", "heightMm": 3200},
    ]
}


# --- CRUD -----------------------------------------------------------------------


def test_create_and_get_project(client: TestClient, alice: AuthedUser) -> None:
    created = create_project(client, alice, "  Lake house  ")
    assert created["name"] == "Lake house"
    assert created["status"] == "draft"
    assert created["currentVersionId"] is None
    assert created["hasSite"] is False and created["floorCount"] == 0
    fetched = client.get(f"{API}/projects/{created['id']}", headers=alice.headers).json()
    assert fetched == created


def test_project_name_validated(client: TestClient, alice: AuthedUser) -> None:
    for name in ["", "x" * 121]:
        response = client.post(f"{API}/projects", json={"name": name}, headers=alice.headers)
        assert response.status_code == 422


def test_list_projects_paginated_newest_first(client: TestClient, alice: AuthedUser) -> None:
    ids = [create_project(client, alice, f"P{i}")["id"] for i in range(5)]
    page = client.get(f"{API}/projects?limit=2&offset=0", headers=alice.headers).json()
    assert page["total"] == 5 and page["limit"] == 2 and page["offset"] == 0
    assert [p["id"] for p in page["items"]] == [ids[4], ids[3]]
    last = client.get(f"{API}/projects?limit=2&offset=4", headers=alice.headers).json()
    assert [p["id"] for p in last["items"]] == [ids[0]]


def test_list_rejects_bad_paging(client: TestClient, alice: AuthedUser) -> None:
    assert client.get(f"{API}/projects?limit=0", headers=alice.headers).status_code == 422
    assert client.get(f"{API}/projects?limit=101", headers=alice.headers).status_code == 422
    assert client.get(f"{API}/projects?offset=-1", headers=alice.headers).status_code == 422


def test_list_filters_by_status(client: TestClient, alice: AuthedUser) -> None:
    a = create_project(client, alice, "A")
    create_project(client, alice, "B")
    client.patch(f"{API}/projects/{a['id']}", json={"status": "archived"}, headers=alice.headers)
    page = client.get(f"{API}/projects?status=archived", headers=alice.headers).json()
    assert [p["id"] for p in page["items"]] == [a["id"]]


def test_update_project(client: TestClient, alice: AuthedUser) -> None:
    project = create_project(client, alice)
    response = client.patch(
        f"{API}/projects/{project['id']}",
        json={"name": "Renamed", "description": "Two storeys", "status": "active"},
        headers=alice.headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert (body["name"], body["description"], body["status"]) == (
        "Renamed",
        "Two storeys",
        "active",
    )
    assert body["updatedAt"] >= project["updatedAt"]
    # Clearing the description is allowed; unknown statuses are not.
    cleared = client.patch(
        f"{API}/projects/{project['id']}", json={"description": None}, headers=alice.headers
    )
    assert cleared.json()["description"] is None
    bad = client.patch(
        f"{API}/projects/{project['id']}", json={"status": "deleted"}, headers=alice.headers
    )
    assert bad.status_code == 422


def test_delete_is_soft_and_hides_project(client: TestClient, alice: AuthedUser) -> None:
    project = create_project(client, alice)
    url = f"{API}/projects/{project['id']}"
    assert client.delete(url, headers=alice.headers).status_code == 204
    assert client.get(url, headers=alice.headers).status_code == 404
    assert client.get(f"{API}/projects", headers=alice.headers).json()["total"] == 0
    assert client.delete(url, headers=alice.headers).status_code == 404


def test_invalid_project_id_is_422(client: TestClient, alice: AuthedUser) -> None:
    assert client.get(f"{API}/projects/not-a-uuid", headers=alice.headers).status_code == 422


# --- site -----------------------------------------------------------------------------


def test_site_round_trip(client: TestClient, alice: AuthedUser) -> None:
    project = create_project(client, alice)
    url = f"{API}/projects/{project['id']}/site"
    missing = client.get(url, headers=alice.headers)
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "site_not_set"

    put = client.put(url, json=SITE, headers=alice.headers)
    assert put.status_code == 200, put.text
    body = put.json()
    assert body["site"]["boundary"] == SITE["site"]["boundary"]
    assert body["site"]["setbacks"]["perEdge"] == [{"edgeIndex": 0, "distanceMm": 3000.0}]
    assert body["constraints"]["maxFloors"] == 2
    assert client.get(url, headers=alice.headers).json() == body
    assert client.get(f"{API}/projects/{project['id']}", headers=alice.headers).json()["hasSite"]

    changed = {**SITE, "site": {**SITE["site"], "northAngleDeg": 45}}
    assert (
        client.put(url, json=changed, headers=alice.headers).json()["site"]["northAngleDeg"] == 45
    )


def test_site_validated_with_design_schema(client: TestClient, alice: AuthedUser) -> None:
    project = create_project(client, alice)
    url = f"{API}/projects/{project['id']}/site"
    clockwise = {"site": {**SITE["site"], "boundary": SITE["site"]["boundary"][::-1]}}
    response = client.put(url, json=clockwise, headers=alice.headers)
    assert response.status_code == 422
    assert "counter-clockwise" in response.json()["error"]["details"][0]["message"]

    bad_road = {"site": {**SITE["site"], "roads": [{"edgeIndex": 7, "widthMm": 6000}]}}
    assert client.put(url, json=bad_road, headers=alice.headers).status_code == 422


# --- floors -------------------------------------------------------------------------------


def test_floors_replace_and_sort(client: TestClient, alice: AuthedUser) -> None:
    project = create_project(client, alice)
    url = f"{API}/projects/{project['id']}/floors"
    assert client.get(url, headers=alice.headers).json() == {"floors": []}
    body = client.put(url, json=FLOORS, headers=alice.headers).json()
    assert [f["level"] for f in body["floors"]] == [0, 1]
    assert body["floors"][0]["heightMm"] == 3200

    single = {"floors": [{"level": 0, "name": "Only floor", "heightMm": 3000}]}
    body = client.put(url, json=single, headers=alice.headers).json()
    assert [f["name"] for f in body["floors"]] == ["Only floor"]
    project_after = client.get(f"{API}/projects/{project['id']}", headers=alice.headers).json()
    assert project_after["floorCount"] == 1


def test_floors_must_form_a_stack(client: TestClient, alice: AuthedUser) -> None:
    project = create_project(client, alice)
    url = f"{API}/projects/{project['id']}/floors"
    cases: list[dict[str, Any]] = [
        {"floors": []},
        {"floors": [{"level": 1, "name": "F1", "heightMm": 3000}]},
        {
            "floors": [
                {"level": 0, "name": "G", "heightMm": 3000},
                {"level": 2, "name": "F2", "heightMm": 3000},
            ]
        },
        {
            "floors": [
                {"level": 0, "name": "G", "heightMm": 3000},
                {"level": 0, "name": "G2", "heightMm": 3000},
            ]
        },
        {"floors": [{"level": 0, "name": "G", "heightMm": 0}]},
    ]
    for case in cases:
        assert client.put(url, json=case, headers=alice.headers).status_code == 422, case


# --- duplicate ------------------------------------------------------------------------------


def test_duplicate_copies_site_floors_and_current_design(
    client: TestClient, alice: AuthedUser, reference_design: dict[str, Any]
) -> None:
    project = create_project(client, alice, "Original")
    pid = project["id"]
    client.put(f"{API}/projects/{pid}/site", json=SITE, headers=alice.headers)
    client.put(f"{API}/projects/{pid}/floors", json=FLOORS, headers=alice.headers)
    v1 = save_version(client, alice, pid, reference_design, None).json()
    reference_design["metadata"]["name"] = "Second"
    save_version(client, alice, pid, reference_design, v1["id"])

    response = client.post(f"{API}/projects/{pid}/duplicate", json={}, headers=alice.headers)
    assert response.status_code == 201
    copy = response.json()
    assert copy["id"] != pid and copy["name"] == "Original (copy)"
    assert copy["hasSite"] and copy["floorCount"] == 2

    versions = client.get(f"{API}/projects/{copy['id']}/versions", headers=alice.headers).json()
    assert versions["total"] == 1
    only = versions["items"][0]
    assert only["source"] == "duplicate" and only["versionNumber"] == 1 and only["isCurrent"]
    doc = client.get(
        f"{API}/projects/{copy['id']}/versions/{only['id']}", headers=alice.headers
    ).json()["document"]
    assert doc["metadata"]["name"] == "Second"

    named = client.post(
        f"{API}/projects/{pid}/duplicate", json={"name": "Variant B"}, headers=alice.headers
    )
    assert named.json()["name"] == "Variant B"


def test_duplicate_of_empty_project(client: TestClient, alice: AuthedUser) -> None:
    project = create_project(client, alice)
    copy = client.post(
        f"{API}/projects/{project['id']}/duplicate", json={}, headers=alice.headers
    ).json()
    assert copy["currentVersionId"] is None and copy["hasSite"] is False
