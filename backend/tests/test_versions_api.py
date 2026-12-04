"""Immutable, versioned design storage."""

import copy
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import DesignVersion
from tests.conftest import AuthedUser, create_project, save_version

API = "/api/v1"


def test_first_save_creates_version_1(
    client: TestClient, alice: AuthedUser, reference_design: dict[str, Any]
) -> None:
    project = create_project(client, alice)
    response = save_version(client, alice, project["id"], reference_design, None, message="v1")
    assert response.status_code == 201, response.text
    version = response.json()
    assert version["versionNumber"] == 1
    assert version["parentVersionId"] is None
    assert version["schemaVersion"] == "1.0.0"
    assert version["source"] == "manual" and version["message"] == "v1"
    assert version["isCurrent"] and version["createdBy"] == alice.id
    project_after = client.get(f"{API}/projects/{project['id']}", headers=alice.headers).json()
    assert project_after["currentVersionId"] == version["id"]


def test_saved_document_round_trips(
    client: TestClient, alice: AuthedUser, reference_design: dict[str, Any]
) -> None:
    project = create_project(client, alice)
    version = save_version(client, alice, project["id"], reference_design, None).json()
    body = client.get(
        f"{API}/projects/{project['id']}/versions/{version['id']}", headers=alice.headers
    ).json()
    doc = body["document"]
    assert doc["schemaVersion"] == "1.0.0"
    assert doc["site"] == {**reference_design["site"], **doc["site"]}
    assert [r["id"] for r in doc["building"]["floors"][0]["rooms"]] == [
        r["id"] for r in reference_design["building"]["floors"][0]["rooms"]
    ]
    # Defaults are filled in explicitly in the stored canonical form.
    assert doc["building"]["defaults"]["exteriorWallThicknessMm"] == 230


def test_every_save_is_validated(
    client: TestClient, alice: AuthedUser, reference_design: dict[str, Any], db: Session
) -> None:
    project = create_project(client, alice)
    broken = copy.deepcopy(reference_design)
    broken["building"]["floors"][0]["openings"][0]["offsetMm"] = 6500  # past wall end
    response = save_version(client, alice, project["id"], broken, None)
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "invalid_design"
    assert any("extends past the end" in d["message"] for d in error["details"])

    for bad in [{}, {"schemaVersion": "9.9.9"}, {**reference_design, "extra": 1}]:
        assert save_version(client, alice, project["id"], bad, None).status_code == 422
    stored = db.scalar(select(func.count()).select_from(DesignVersion))
    assert stored == 0


def test_stale_base_version_is_rejected_not_overwritten(
    client: TestClient, alice: AuthedUser, reference_design: dict[str, Any]
) -> None:
    pid = create_project(client, alice)["id"]
    v1 = save_version(client, alice, pid, reference_design, None).json()
    v2 = save_version(client, alice, pid, reference_design, v1["id"]).json()
    assert v2["versionNumber"] == 2 and v2["parentVersionId"] == v1["id"]

    # A second editor still on v1 tries to save.
    stale = save_version(client, alice, pid, reference_design, v1["id"])
    assert stale.status_code == 409
    error = stale.json()["error"]
    assert error["code"] == "version_conflict"
    assert error["details"] == [{"currentVersionId": v2["id"]}]
    # A client that thinks there is no design yet is also rejected.
    assert save_version(client, alice, pid, reference_design, None).status_code == 409


def test_versions_listed_newest_first(
    client: TestClient, alice: AuthedUser, reference_design: dict[str, Any]
) -> None:
    pid = create_project(client, alice)["id"]
    base = None
    for _ in range(3):
        base = save_version(client, alice, pid, reference_design, base).json()["id"]
    page = client.get(f"{API}/projects/{pid}/versions?limit=2", headers=alice.headers).json()
    assert page["total"] == 3
    assert [v["versionNumber"] for v in page["items"]] == [3, 2]
    assert [v["isCurrent"] for v in page["items"]] == [True, False]
    assert "document" not in page["items"][0]


def test_restore_creates_a_new_version(
    client: TestClient, alice: AuthedUser, reference_design: dict[str, Any]
) -> None:
    pid = create_project(client, alice)["id"]
    v1 = save_version(client, alice, pid, reference_design, None).json()
    changed = copy.deepcopy(reference_design)
    changed["metadata"]["name"] = "Changed"
    v2 = save_version(client, alice, pid, changed, v1["id"]).json()

    response = client.post(
        f"{API}/projects/{pid}/versions/{v1['id']}/restore",
        json={"baseVersionId": v2["id"]},
        headers=alice.headers,
    )
    assert response.status_code == 201
    v3 = response.json()
    assert v3["versionNumber"] == 3
    assert v3["source"] == "restore"
    assert v3["restoredFromVersionId"] == v1["id"]
    assert v3["parentVersionId"] == v2["id"]
    assert v3["message"] == "Restored version 1"

    restored = client.get(f"{API}/projects/{pid}/versions/{v3['id']}", headers=alice.headers)
    original = client.get(f"{API}/projects/{pid}/versions/{v1['id']}", headers=alice.headers)
    assert restored.json()["document"] == original.json()["document"]
    # History is intact: v2 is still there, unchanged.
    v2_again = client.get(f"{API}/projects/{pid}/versions/{v2['id']}", headers=alice.headers)
    assert v2_again.json()["document"]["metadata"]["name"] == "Changed"


def test_restore_requires_current_base(
    client: TestClient, alice: AuthedUser, reference_design: dict[str, Any]
) -> None:
    pid = create_project(client, alice)["id"]
    v1 = save_version(client, alice, pid, reference_design, None).json()
    save_version(client, alice, pid, reference_design, v1["id"])
    response = client.post(
        f"{API}/projects/{pid}/versions/{v1['id']}/restore",
        json={"baseVersionId": v1["id"]},
        headers=alice.headers,
    )
    assert response.status_code == 409


def test_version_from_another_project_not_found(
    client: TestClient, alice: AuthedUser, reference_design: dict[str, Any]
) -> None:
    p1 = create_project(client, alice, "One")["id"]
    p2 = create_project(client, alice, "Two")["id"]
    v = save_version(client, alice, p1, reference_design, None).json()
    assert (
        client.get(f"{API}/projects/{p2}/versions/{v['id']}", headers=alice.headers).status_code
        == 404
    )
    restore = client.post(
        f"{API}/projects/{p2}/versions/{v['id']}/restore",
        json={"baseVersionId": None},
        headers=alice.headers,
    )
    assert restore.status_code == 404


def test_server_only_sources_rejected(
    client: TestClient, alice: AuthedUser, reference_design: dict[str, Any]
) -> None:
    pid = create_project(client, alice)["id"]
    for source in ["restore", "duplicate"]:
        response = save_version(client, alice, pid, reference_design, None, source=source)
        assert response.status_code == 422
    ok = save_version(client, alice, pid, reference_design, None, source="generator")
    assert ok.status_code == 201 and ok.json()["source"] == "generator"


def test_there_is_no_way_to_edit_or_delete_a_version(
    client: TestClient, alice: AuthedUser, reference_design: dict[str, Any]
) -> None:
    pid = create_project(client, alice)["id"]
    v = save_version(client, alice, pid, reference_design, None).json()
    url = f"{API}/projects/{pid}/versions/{v['id']}"
    for method in ("put", "patch", "delete"):
        response = client.request(method, url, json={}, headers=alice.headers)
        assert response.status_code == 405, method
        assert response.json()["error"]["code"] == "method_not_allowed"
