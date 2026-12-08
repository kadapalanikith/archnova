"""Users can never see or change another user's projects.

Every project-scoped endpoint is exercised as a second user; each must answer
404 (never 403, so a project's existence is not confirmed) and change nothing.
"""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.conftest import AuthedUser, create_project, save_version

API = "/api/v1"
SITE = {
    "site": {"boundary": [{"x": 0, "y": 0}, {"x": 5000, "y": 0}, {"x": 5000, "y": 5000}]},
}


@pytest.fixture
def alices_project(
    client: TestClient, alice: AuthedUser, reference_design: dict[str, Any]
) -> dict[str, str]:
    project = create_project(client, alice, "Alice's house")
    pid = project["id"]
    client.put(f"{API}/projects/{pid}/site", json=SITE, headers=alice.headers)
    version = save_version(client, alice, pid, reference_design, None).json()
    return {"pid": pid, "vid": version["id"]}


def _requests(ids: dict[str, str], design: dict[str, Any]) -> list[tuple[str, str, Any]]:
    p, v = ids["pid"], ids["vid"]
    return [
        ("GET", f"/projects/{p}", None),
        ("PATCH", f"/projects/{p}", {"name": "pwned"}),
        ("DELETE", f"/projects/{p}", None),
        ("POST", f"/projects/{p}/duplicate", {}),
        ("GET", f"/projects/{p}/site", None),
        ("PUT", f"/projects/{p}/site", SITE),
        ("GET", f"/projects/{p}/floors", None),
        ("PUT", f"/projects/{p}/floors", {"floors": [{"level": 0, "name": "G", "heightMm": 3000}]}),
        ("GET", f"/projects/{p}/requirements", None),
        ("PUT", f"/projects/{p}/requirements", {"requirements": {}}),
        ("GET", f"/projects/{p}/versions", None),
        ("POST", f"/projects/{p}/versions", {"baseVersionId": v, "document": design}),
        ("GET", f"/projects/{p}/versions/{v}", None),
        ("POST", f"/projects/{p}/versions/{v}/restore", {"baseVersionId": v}),
        ("GET", f"/projects/{p}/site/analysis", None),
        ("GET", f"/projects/{p}/versions/{v}/analysis", None),
        ("POST", f"/projects/{p}/versions/{v}/analysis", {"options": {}}),
    ]


def test_other_user_gets_404_everywhere_and_changes_nothing(
    client: TestClient,
    alice: AuthedUser,
    bob: AuthedUser,
    alices_project: dict[str, str],
    reference_design: dict[str, Any],
) -> None:
    for method, path, body in _requests(alices_project, reference_design):
        response = client.request(method, API + path, json=body, headers=bob.headers)
        assert response.status_code == 404, f"{method} {path} -> {response.status_code}"
        assert response.json()["error"]["code"] == "not_found"

    pid = alices_project["pid"]
    project = client.get(f"{API}/projects/{pid}", headers=alice.headers).json()
    assert project["name"] == "Alice's house"
    assert project["currentVersionId"] == alices_project["vid"]
    assert client.get(f"{API}/projects/{pid}/versions", headers=alice.headers).json()["total"] == 1
    assert client.get(f"{API}/projects", headers=bob.headers).json()["total"] == 0


def test_unauthenticated_requests_get_401_everywhere(
    client: TestClient, alices_project: dict[str, str], reference_design: dict[str, Any]
) -> None:
    requests = [*_requests(alices_project, reference_design), ("GET", "/projects", None)]
    for method, path, body in requests:
        response = client.request(method, API + path, json=body)
        assert response.status_code == 401, f"{method} {path}"


def test_existing_and_missing_projects_look_the_same(
    client: TestClient, bob: AuthedUser, alices_project: dict[str, str]
) -> None:
    existing = client.get(f"{API}/projects/{alices_project['pid']}", headers=bob.headers)
    missing = client.get(
        f"{API}/projects/00000000-0000-0000-0000-000000000000", headers=bob.headers
    )
    assert existing.status_code == missing.status_code == 404
    assert existing.json() == missing.json()


def test_listing_shows_only_own_projects(
    client: TestClient, alice: AuthedUser, bob: AuthedUser, alices_project: dict[str, str]
) -> None:
    create_project(client, bob, "Bob's house")
    alice_names = [
        p["name"] for p in client.get(f"{API}/projects", headers=alice.headers).json()["items"]
    ]
    bob_names = [
        p["name"] for p in client.get(f"{API}/projects", headers=bob.headers).json()["items"]
    ]
    assert alice_names == ["Alice's house"]
    assert bob_names == ["Bob's house"]
