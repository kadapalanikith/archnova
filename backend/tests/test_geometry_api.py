"""Geometry engine API: stateless endpoints and project-scoped analysis.

The engine's behaviour is tested in ``tests/geometry``; these tests pin the
HTTP contract: shapes of requests and responses, error codes, auth, and that
nothing here writes to stored designs.
"""

import copy
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.engines.geometry import RULES
from tests.conftest import AuthedUser, create_project, save_version
from tests.geometry.builders import find, floor_of, grid_house, rect

API = "/api/v1"
SITE_9x15: dict[str, Any] = {
    "boundary": [
        {"x": 0, "y": 0},
        {"x": 9000, "y": 0},
        {"x": 9000, "y": 15000},
        {"x": 0, "y": 15000},
    ],
    "roads": [{"edgeIndex": 0, "widthMm": 9000}],
    "setbacks": {"defaultMm": 1000, "perEdge": [{"edgeIndex": 0, "distanceMm": 3000}]},
}


def post(client: TestClient, user: AuthedUser, path: str, body: Any) -> Any:
    return client.post(f"{API}{path}", json=body, headers=user.headers)


# --- rules ----------------------------------------------------------------------------------


def test_rules_catalogue(client: TestClient, alice: AuthedUser) -> None:
    response = client.get(f"{API}/geometry/rules", headers=alice.headers)
    assert response.status_code == 200
    body = response.json()
    assert body["engineVersion"] == "1.0.0"
    assert "not architectural or structural approval" in body["disclaimer"]
    ids = [r["id"] for r in body["rules"]]
    assert ids == sorted(RULES)
    overlap = next(r for r in body["rules"] if r["id"] == "room.overlap")
    assert overlap == {
        "id": "room.overlap",
        "category": "geometry",
        "severity": "error",
        "basis": "geometric_fact",
        "title": "Rooms overlap",
        "description": RULES["room.overlap"].description,
    }


# --- plot shapes ----------------------------------------------------------------------------


def test_plot_shape_builders(client: TestClient, alice: AuthedUser) -> None:
    rect_body = post(
        client,
        alice,
        "/geometry/plot-shape",
        {"shape": "rectangle", "widthMm": 9000, "depthMm": 15000},
    ).json()
    assert rect_body["boundary"][2] == {"x": 9000, "y": 15000}
    assert rect_body["edgeLabels"] == ["Front", "Right side", "Rear", "Left side"]
    assert rect_body["reoriented"] is False

    tapered = post(
        client,
        alice,
        "/geometry/plot-shape",
        {
            "shape": "tapered",
            "widthMm": 9000,
            "rearWidthMm": 12000,
            "depthMm": 20000,
            "rearOffsetMm": -1500,
        },
    ).json()
    assert tapered["boundary"][3] == {"x": -1500, "y": 20000}

    clockwise = [
        {"x": 0, "y": 0},
        {"x": 0, "y": 10000},
        {"x": 8000, "y": 10000},
        {"x": 8000, "y": 0},
    ]
    poly = post(
        client, alice, "/geometry/plot-shape", {"shape": "polygon", "corners": clockwise}
    ).json()
    assert poly["reoriented"] is True
    assert poly["sourceEdges"] == [3, 2, 1, 0]
    # The result is accepted as a canonical site boundary as is.
    site = post(client, alice, "/geometry/site", {"site": {"boundary": poly["boundary"]}})
    assert site.status_code == 200


@pytest.mark.parametrize(
    "body",
    [
        {"shape": "rectangle", "widthMm": 9000},
        {"shape": "tapered", "widthMm": 9000, "depthMm": 9000},
        {"shape": "polygon"},
        {
            "shape": "polygon",
            "corners": [{"x": 0, "y": 0}, {"x": 10, "y": 10}, {"x": 10, "y": 0}, {"x": 0, "y": 10}],
        },
        {
            "shape": "polygon",
            "corners": [{"x": 0, "y": 0}, {"x": 0.1, "y": 0}, {"x": 5000, "y": 5000}],
        },
    ],
)
def test_plot_shape_refuses_incomplete_or_crossing_input(
    client: TestClient, alice: AuthedUser, body: dict[str, Any]
) -> None:
    response = post(client, alice, "/geometry/plot-shape", body)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_plot"


def test_plot_shape_schema_errors_use_the_standard_format(
    client: TestClient, alice: AuthedUser
) -> None:
    response = post(client, alice, "/geometry/plot-shape", {"shape": "circle"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    response = post(
        client, alice, "/geometry/plot-shape", {"shape": "rectangle", "widthMm": -1, "depthMm": 5}
    )
    assert response.status_code == 422


# --- site -----------------------------------------------------------------------------------


def test_site_analysis(client: TestClient, alice: AuthedUser) -> None:
    response = post(
        client,
        alice,
        "/geometry/site",
        {
            "site": SITE_9x15,
            "constraints": {"maxGroundCoverageRatio": 0.5},
            "options": {"minUsableWidthMm": 500},
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["plot"]["areaM2"] == 135
    assert body["buildable"]["status"] == "ok"
    assert body["buildable"]["areaMm2"] == 7000 * 11000
    assert body["buildable"]["maxFootprintMm2"] == 67.5e6  # coverage cap is smaller
    assert body["report"]["issues"] == [] and body["report"]["geometryValid"]


def test_site_analysis_reports_empty_buildable_area(client: TestClient, alice: AuthedUser) -> None:
    site = {**SITE_9x15, "setbacks": {"defaultMm": 5000}}
    body = post(client, alice, "/geometry/site", {"site": site}).json()
    assert body["buildable"]["status"] == "empty"
    rules = {i["ruleId"] for i in body["report"]["issues"]}
    assert {"buildable.empty", "setback.opposite_exceed_width"} <= rules
    assert "setback.exceeds_plot_depth" not in rules  # 5 m < 9 m from any single edge


def test_site_analysis_rejects_invalid_site(client: TestClient, alice: AuthedUser) -> None:
    clockwise = {"boundary": list(reversed(SITE_9x15["boundary"]))}
    response = post(client, alice, "/geometry/site", {"site": clockwise})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


# --- design analysis ------------------------------------------------------------------------


def test_analyze_design(client: TestClient, alice: AuthedUser) -> None:
    doc = grid_house()
    response = post(client, alice, "/geometry/analyze", {"document": doc})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["schemaVersion"] == "1.0.0"
    assert [f["level"] for f in body["floors"]] == [0, 1]
    assert body["report"]["summary"]["errors"] == 0
    assert body["circulation"]["checked"] and body["circulation"]["unreachableRoomIds"] == []
    room = body["floors"][0]["rooms"][0]
    assert set(room["clear"]) == {"widthMm", "lengthMm", "areaMm2", "areaM2"}
    # Deterministic: the same request gives the same bytes.
    again = post(client, alice, "/geometry/analyze", {"document": doc})
    assert again.content == response.content


def test_analyze_design_with_options(client: TestClient, alice: AuthedUser) -> None:
    options = {
        "roomRules": [
            {
                "roomTypes": ["bedroom"],
                "minClearWidthMm": 9000,
                "source": "regulation",
                "reference": "Bylaw 4.2",
            }
        ]
    }
    body = post(
        client, alice, "/geometry/analyze", {"document": grid_house(), "options": options}
    ).json()
    issues = [i for i in body["report"]["issues"] if i["ruleId"] == "room.min_dimension"]
    assert issues and all(i["category"] == "regulation" for i in issues)
    assert "(Bylaw 4.2)" in issues[0]["message"]
    issue = issues[0]
    assert set(issue) == {
        "id",
        "ruleId",
        "severity",
        "category",
        "elements",
        "message",
        "measurements",
        "suggestion",
        "location",
    }
    assert issue["elements"][0]["kind"] == "room" and issue["elements"][0]["floorId"] == "floor-L0"


def test_analyze_design_refuses_schema_invalid_documents(
    client: TestClient, alice: AuthedUser, reference_design: dict[str, Any]
) -> None:
    broken = copy.deepcopy(reference_design)
    broken["building"]["floors"][0]["rooms"][0]["boundary"].reverse()  # clockwise
    response = post(client, alice, "/geometry/analyze", {"document": broken})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_design"
    future = {**reference_design, "schemaVersion": "9.0.0"}
    assert (
        post(client, alice, "/geometry/analyze", {"document": future}).json()["error"]["code"]
        == "invalid_design"
    )


def test_analyze_reports_geometry_problems_without_refusing(
    client: TestClient, alice: AuthedUser
) -> None:
    doc = grid_house()
    floor_of(doc)["rooms"].append(
        {"id": "extra", "name": "Extra", "type": "store", "boundary": rect(1615, 3115, 3000, 5000)}
    )
    response = post(client, alice, "/geometry/analyze", {"document": doc})
    assert response.status_code == 200
    body = response.json()
    assert not body["report"]["geometryValid"]
    assert "room.overlap" in {i["ruleId"] for i in body["report"]["issues"]}


# --- operations -----------------------------------------------------------------------------


def test_operation_applied_and_undone_over_http(client: TestClient, alice: AuthedUser) -> None:
    doc = grid_house()
    room_id = floor_of(doc)["rooms"][0]["id"]
    applied = post(
        client,
        alice,
        "/geometry/operations",
        {
            "document": doc,
            "operations": [
                {
                    "op": "modifyDimensions",
                    "elementId": room_id,
                    "values": {"ceilingHeightMm": 2900},
                }
            ],
        },
    ).json()
    assert applied["status"] == "applied" and applied["applied"] is True
    assert find(applied["document"], room_id)["ceilingHeightMm"] == 2900
    assert applied["affectedElementIds"] == [room_id]
    assert applied["analysis"]["report"]["engineVersion"] == "1.0.0"

    undone = post(
        client,
        alice,
        "/geometry/operations",
        {"document": applied["document"], "operations": applied["inverse"]},
    ).json()
    assert undone["status"] == "applied"
    assert (
        undone["document"]
        == post(
            client,
            alice,
            "/geometry/operations",
            {
                "document": doc,
                "operations": [{"op": "applyChanges", "changes": []}],
            },
        ).json()["document"]
    )  # the canonical form of the original


def test_invalid_operation_returns_the_original_document(
    client: TestClient, alice: AuthedUser
) -> None:
    doc = grid_house()
    canonical = post(
        client,
        alice,
        "/geometry/operations",
        {"document": doc, "operations": [{"op": "applyChanges", "changes": []}]},
    ).json()["document"]
    body = post(
        client,
        alice,
        "/geometry/operations",
        {
            "document": doc,
            "operations": [
                {"op": "removeRoom", "roomId": floor_of(doc)["rooms"][0]["id"]},
                {"op": "moveOpening", "openingId": "does-not-exist", "offsetMm": 100},
            ],
        },
    )
    assert body.status_code == 200
    result = body.json()
    assert result["status"] == "invalid" and result["applied"] is False
    assert result["error"]["code"] == "not_found" and result["error"]["operationIndex"] == 1
    assert result["document"] == canonical  # the first operation was rolled back too
    assert result["changes"] == [] and result["inverse"] == []


def test_reject_policy_over_http(client: TestClient, alice: AuthedUser) -> None:
    doc = grid_house()
    overlap = {
        "op": "addRoom",
        "floorId": "floor-L0",
        "room": {"id": "x", "name": "X", "type": "store", "boundary": rect(1615, 3115, 3000, 5000)},
    }
    allowed = post(
        client, alice, "/geometry/operations", {"document": doc, "operations": [overlap]}
    ).json()
    assert allowed["status"] == "applied" and allowed["introducedIssueIds"]
    rejected = post(
        client,
        alice,
        "/geometry/operations",
        {"document": doc, "operations": [overlap], "policy": "reject_new_errors"},
    ).json()
    assert rejected["status"] == "rejected" and rejected["error"]["code"] == "introduces_errors"
    assert any(d["ruleId"] == "room.overlap" for d in rejected["error"]["details"])
    with pytest.raises(KeyError):
        find(rejected["document"], "x")  # the original came back
    assert rejected["analysis"] is not None  # of the refused result, to explain it


@pytest.mark.parametrize(
    ("operations", "code"),
    [
        ([], "validation_error"),
        ([{"op": "teleportRoom", "roomId": "a"}], "validation_error"),
        ([{"op": "moveRoom", "roomId": "a", "dxMm": 1e9, "dyMm": 0}], "validation_error"),
        ([{"op": "removeWall", "wallId": "w"}] * 21, "validation_error"),
    ],
)
def test_malformed_operation_requests_are_422(
    client: TestClient, alice: AuthedUser, operations: list[Any], code: str
) -> None:
    response = post(
        client, alice, "/geometry/operations", {"document": grid_house(), "operations": operations}
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == code


def test_operations_never_touch_saved_versions(client: TestClient, alice: AuthedUser) -> None:
    project = create_project(client, alice)
    pid = project["id"]
    doc = grid_house()
    version = save_version(client, alice, pid, doc, None).json()
    stored = client.get(
        f"{API}/projects/{pid}/versions/{version['id']}", headers=alice.headers
    ).json()["document"]
    room_id = floor_of(doc)["rooms"][0]["id"]
    post(
        client,
        alice,
        "/geometry/operations",
        {"document": stored, "operations": [{"op": "removeRoom", "roomId": room_id}]},
    )
    after = client.get(
        f"{API}/projects/{pid}/versions/{version['id']}", headers=alice.headers
    ).json()["document"]
    assert after == stored
    assert client.get(f"{API}/projects/{pid}/versions", headers=alice.headers).json()["total"] == 1


# --- project-scoped analysis ----------------------------------------------------------------


def test_project_site_analysis(client: TestClient, alice: AuthedUser) -> None:
    pid = create_project(client, alice)["id"]
    missing = client.get(f"{API}/projects/{pid}/site/analysis", headers=alice.headers)
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "site_not_set"
    client.put(f"{API}/projects/{pid}/site", json={"site": SITE_9x15}, headers=alice.headers)
    body = client.get(f"{API}/projects/{pid}/site/analysis", headers=alice.headers).json()
    assert body["buildable"]["areaMm2"] == 7000 * 11000
    assert body["plot"]["edges"][0]["roadFacing"] is True


def test_project_version_analysis_compares_the_brief(client: TestClient, alice: AuthedUser) -> None:
    pid = create_project(client, alice)["id"]
    vid = save_version(client, alice, pid, grid_house(), None).json()["id"]
    url = f"{API}/projects/{pid}/versions/{vid}/analysis"
    without_brief = client.get(url, headers=alice.headers).json()
    assert "programme.room_count" not in {i["ruleId"] for i in without_brief["report"]["issues"]}

    brief = {
        "bedrooms": 9,
        "bathrooms": 1,
        "kitchen": {"count": 1},
        "livingRooms": 0,
        "balconies": 0,
    }
    assert (
        client.put(
            f"{API}/projects/{pid}/requirements",
            json={"requirements": brief},
            headers=alice.headers,
        ).status_code
        == 200
    )
    with_brief = client.get(url, headers=alice.headers).json()
    counts = [i for i in with_brief["report"]["issues"] if i["ruleId"] == "programme.room_count"]
    assert any("9 bedrooms" in i["message"] for i in counts)

    with_options = client.post(
        url, json={"options": {"minWallSegmentMm": 0}}, headers=alice.headers
    )
    assert with_options.status_code == 200
    bad_options = client.post(
        url, json={"options": {"minWallSegmentMm": -1}}, headers=alice.headers
    )
    assert bad_options.status_code == 422


def test_project_version_analysis_of_unknown_version_is_404(
    client: TestClient, alice: AuthedUser
) -> None:
    pid = create_project(client, alice)["id"]
    response = client.get(
        f"{API}/projects/{pid}/versions/00000000-0000-0000-0000-000000000000/analysis",
        headers=alice.headers,
    )
    assert response.status_code == 404


# --- auth -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/geometry/rules"),
        ("POST", "/geometry/plot-shape"),
        ("POST", "/geometry/site"),
        ("POST", "/geometry/analyze"),
        ("POST", "/geometry/operations"),
    ],
)
def test_stateless_geometry_endpoints_require_authentication(
    client: TestClient, method: str, path: str
) -> None:
    response = client.request(method, f"{API}{path}", json={})
    assert response.status_code == 401


def test_designs_beyond_the_engine_budget_are_422(client: TestClient, alice: AuthedUser) -> None:
    from tests.geometry.benchmark import star_room_design

    too_many_corners = star_room_design(rooms=10)
    for path, body in (
        ("/geometry/analyze", {"document": too_many_corners}),
        (
            "/geometry/operations",
            {
                "document": too_many_corners,
                "operations": [{"op": "removeRoom", "roomId": "star-0"}],
            },
        ),
    ):
        response = post(client, alice, path, body)
        assert response.status_code == 422, path
        assert response.json()["error"]["code"] == "design_too_large"
    # Saving is not limited by the engine budget; analysing the saved version is.
    pid = create_project(client, alice)["id"]
    vid = save_version(client, alice, pid, too_many_corners, None).json()["id"]
    response = client.get(f"{API}/projects/{pid}/versions/{vid}/analysis", headers=alice.headers)
    assert response.status_code == 422 and response.json()["error"]["code"] == "design_too_large"


@pytest.mark.parametrize("count", [1, 20])
def test_operation_batches_up_to_twenty_are_accepted(
    client: TestClient, alice: AuthedUser, count: int
) -> None:
    doc = grid_house()
    room_id = floor_of(doc)["rooms"][0]["id"]
    ops = [
        {"op": "modifyDimensions", "elementId": room_id, "values": {"ceilingHeightMm": 2700 + k}}
        for k in range(count)
    ]
    response = post(client, alice, "/geometry/operations", {"document": doc, "operations": ops})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["status"] == "applied"
    assert find(result["document"], room_id)["ceilingHeightMm"] == 2700 + count - 1
    assert len(result["changes"]) == count


def test_operation_batch_of_twenty_one_is_refused(client: TestClient, alice: AuthedUser) -> None:
    doc = grid_house()
    room_id = floor_of(doc)["rooms"][0]["id"]
    ops = [
        {"op": "modifyDimensions", "elementId": room_id, "values": {"ceilingHeightMm": 2700}}
    ] * 21
    response = post(client, alice, "/geometry/operations", {"document": doc, "operations": ops})
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["details"][0]["loc"] == ["body", "operations"]
    assert error["details"][0]["type"] == "too_long"


def _chair_replay(count: int) -> list[dict[str, Any]]:
    """Add and remove a chair alternately: ``count`` small, valid changes."""
    chair = {
        "id": "chair",
        "catalogId": "chair",
        "center": {"x": 3000, "y": 5000},
        "widthMm": 450,
        "depthMm": 450,
    }
    base = {"collection": "furniture", "floorId": "floor-L0", "id": "chair", "index": 0}
    return [
        {**base, "action": "add", "after": chair} if k % 2 == 0 else {**base, "action": "remove"}
        for k in range(count)
    ]


def test_apply_changes_limit_over_http(client: TestClient, alice: AuthedUser) -> None:
    doc = grid_house()
    ok = post(
        client,
        alice,
        "/geometry/operations",
        {
            "document": doc,
            "operations": [{"op": "applyChanges", "changes": _chair_replay(2000)}],
        },
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["status"] == "applied"
    assert ok.json()["document"]["building"]["floors"][0].get("furniture", []) == []
    too_many = post(
        client,
        alice,
        "/geometry/operations",
        {
            "document": doc,
            "operations": [{"op": "applyChanges", "changes": _chair_replay(2001)}],
        },
    )
    assert too_many.status_code == 422
    error = too_many.json()["error"]
    assert error["code"] == "validation_error"
    assert any(d["type"] == "too_long" and "changes" in d["loc"] for d in error["details"])


def test_batch_recording_too_many_changes_is_a_normal_invalid_result(
    client: TestClient, alice: AuthedUser
) -> None:
    doc = grid_house()
    canonical = post(
        client,
        alice,
        "/geometry/operations",
        {"document": doc, "operations": [{"op": "applyChanges", "changes": []}]},
    ).json()["document"]
    response = post(
        client,
        alice,
        "/geometry/operations",
        {
            "document": doc,
            "operations": [
                {"op": "applyChanges", "changes": _chair_replay(2000)},
                {"op": "moveRoom", "roomId": "L0-r0-0", "dxMm": 10, "dyMm": 0},
            ],
        },
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["status"] == "invalid" and result["applied"] is False
    assert result["error"]["code"] == "too_many_changes"
    assert result["document"] == canonical
    assert result["changes"] == [] and result["inverse"] == []
