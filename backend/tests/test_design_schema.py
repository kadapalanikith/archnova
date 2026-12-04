"""Structural validation of the canonical design schema (v1.0.0)."""

from typing import Any

import pytest
from pydantic import ValidationError

from app.schemas.design import (
    DesignDocument,
    UnsupportedSchemaVersionError,
    load_document,
    upgrade_document,
)

Raw = dict[str, Any]


def ground(doc: Raw) -> Raw:
    return doc["building"]["floors"][0]


def assert_invalid(doc: Raw, message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        DesignDocument.model_validate(doc)


# --- valid documents -------------------------------------------------------


def test_reference_fixture_is_valid(reference_design: Raw) -> None:
    design = load_document(reference_design)
    assert [f.level for f in design.building.floors] == [0, 1]
    assert design.building.floors[0].openings[0].door is not None
    assert design.building.floors[0].openings[0].door.is_main_entrance


def test_round_trip_is_stable(reference_design: Raw) -> None:
    once = DesignDocument.model_validate(reference_design)
    dumped = once.model_dump(mode="json", by_alias=True)
    assert "schemaVersion" in dumped and "schema_version" not in dumped
    assert DesignDocument.model_validate(dumped) == once


def test_door_and_window_specs_defaulted_from_kind(reference_design: Raw) -> None:
    design = DesignDocument.model_validate(reference_design)
    window = next(o for o in design.building.floors[0].openings if o.id == "g-o-livwin")
    assert window.window is not None and window.door is None


def test_floor_elevations_are_derived(reference_design: Raw) -> None:
    reference_design["building"]["floors"].insert(
        0, {"id": "floor-b1", "level": -1, "name": "Basement", "heightMm": 2800}
    )
    building = DesignDocument.model_validate(reference_design).building
    assert building.floor_elevation_mm(0) == 450
    assert building.floor_elevation_mm(1) == 3450
    assert building.floor_elevation_mm(-1) == 450 - 2800
    with pytest.raises(KeyError):
        building.floor_elevation_mm(5)


# --- polygons --------------------------------------------------------------


def test_clockwise_polygon_rejected(reference_design: Raw) -> None:
    reference_design["site"]["boundary"].reverse()
    assert_invalid(reference_design, "counter-clockwise")


def test_repeated_closing_vertex_rejected(reference_design: Raw) -> None:
    boundary = reference_design["site"]["boundary"]
    boundary.append(dict(boundary[0]))
    assert_invalid(reference_design, "coincide")


def test_collinear_polygon_rejected(reference_design: Raw) -> None:
    reference_design["site"]["boundary"] = [
        {"x": 0, "y": 0},
        {"x": 1000, "y": 0},
        {"x": 2000, "y": 0},
    ]
    assert_invalid(reference_design, "zero area")


def test_non_finite_coordinates_rejected(reference_design: Raw) -> None:
    reference_design["site"]["boundary"][1]["x"] = float("nan")
    assert_invalid(reference_design, "finite")


def test_out_of_range_coordinates_rejected(reference_design: Raw) -> None:
    reference_design["site"]["boundary"][2]["x"] = 5_000_000
    assert_invalid(reference_design, "less than or equal")


# --- site ------------------------------------------------------------------


def test_road_edge_out_of_range_rejected(reference_design: Raw) -> None:
    reference_design["site"]["roads"][0]["edgeIndex"] = 4
    assert_invalid(reference_design, "road edgeIndex 4 out of range")


def test_duplicate_setback_edge_rejected(reference_design: Raw) -> None:
    reference_design["site"]["setbacks"]["perEdge"].append({"edgeIndex": 0, "distanceMm": 10})
    assert_invalid(reference_design, "same edge")


# --- references and openings -----------------------------------------------


def test_opening_on_unknown_wall_rejected(reference_design: Raw) -> None:
    ground(reference_design)["openings"][0]["wallId"] = "f1-w-s"  # exists, but on floor 1
    assert_invalid(reference_design, "not on floor floor-0")


def test_opening_past_wall_end_rejected(reference_design: Raw) -> None:
    ground(reference_design)["openings"][0]["offsetMm"] = 6500  # wall is 7000 long, door 1000
    assert_invalid(reference_design, "extends past the end")


def test_opening_taller_than_wall_rejected(reference_design: Raw) -> None:
    ground(reference_design)["openings"][1]["sillHeightMm"] = 2000  # 2000 + 1200 > 3000
    assert_invalid(reference_design, "taller than wall")


def test_door_spec_on_window_rejected(reference_design: Raw) -> None:
    ground(reference_design)["openings"][1]["door"] = {"operation": "sliding"}
    assert_invalid(reference_design, "only valid when kind is 'door'")


def test_furniture_in_unknown_room_rejected(reference_design: Raw) -> None:
    ground(reference_design)["furniture"][0]["roomId"] = "f1-bed"
    assert_invalid(reference_design, "references room f1-bed")


def test_zero_length_wall_rejected(reference_design: Raw) -> None:
    wall = ground(reference_design)["walls"][4]
    wall["end"] = dict(wall["start"])
    assert_invalid(reference_design, "zero length")


def test_duplicate_ids_across_floors_rejected(reference_design: Raw) -> None:
    reference_design["building"]["floors"][1]["rooms"][0]["id"] = "g-living"
    assert_invalid(reference_design, "used more than once")


# --- floors and building -----------------------------------------------------


def test_floor_level_gap_rejected(reference_design: Raw) -> None:
    reference_design["building"]["floors"][1]["level"] = 2
    ground(reference_design)["staircases"][0]["toLevel"] = 2
    assert_invalid(reference_design, "consecutive")


def test_missing_ground_floor_rejected(reference_design: Raw) -> None:
    floors = reference_design["building"]["floors"]
    floors[0]["level"], floors[1]["level"] = 1, 2
    floors[0]["staircases"][0]["toLevel"] = 2
    assert_invalid(reference_design, "ground floor")


def test_unordered_floors_rejected(reference_design: Raw) -> None:
    reference_design["building"]["floors"].reverse()
    assert_invalid(reference_design, "ordered by level")


def test_stair_to_missing_level_rejected(reference_design: Raw) -> None:
    ground(reference_design)["staircases"][0]["toLevel"] = 3
    assert_invalid(reference_design, "not another floor")


def test_sloped_roof_requires_pitch(reference_design: Raw) -> None:
    reference_design["building"]["roof"] = {"type": "gable"}
    assert_invalid(reference_design, "needs pitchDeg")


def test_unknown_fields_rejected(reference_design: Raw) -> None:
    ground(reference_design)["rooms"][0]["colour"] = "red"
    assert_invalid(reference_design, "Extra inputs are not permitted")


def test_unknown_room_type_rejected(reference_design: Raw) -> None:
    ground(reference_design)["rooms"][0]["type"] = "ballroom"
    assert_invalid(reference_design, "type")


# --- versioning ---------------------------------------------------------------


def test_missing_schema_version_rejected(reference_design: Raw) -> None:
    del reference_design["schemaVersion"]
    with pytest.raises(UnsupportedSchemaVersionError, match="no schemaVersion"):
        upgrade_document(reference_design)


def test_unknown_schema_version_rejected(reference_design: Raw) -> None:
    reference_design["schemaVersion"] = "0.9.0"
    with pytest.raises(UnsupportedSchemaVersionError, match="no upgrade path"):
        load_document(reference_design)


def test_upgrade_does_not_mutate_input(reference_design: Raw) -> None:
    upgraded = upgrade_document(reference_design)
    assert upgraded is not reference_design
    assert upgraded == reference_design
