"""Guarantees enforced by the database itself, independent of the API."""

import uuid

import pytest
from sqlalchemy import Connection, text
from sqlalchemy.exc import DBAPIError, IntegrityError

USER = uuid.UUID(int=1)
PROJECT = uuid.UUID(int=2)
VERSION = uuid.UUID(int=3)


@pytest.fixture
def seeded(db_connection: Connection) -> Connection:
    db_connection.execute(
        text(
            "INSERT INTO users (id, email, password_hash, display_name, preferred_units, status)"
            " VALUES (:id, 'seed@example.com', 'x', 'Seed', 'metric', 'active')"
        ),
        {"id": USER},
    )
    db_connection.execute(
        text("INSERT INTO projects (id, owner_id, name, status) VALUES (:p, :u, 'P', 'draft')"),
        {"p": PROJECT, "u": USER},
    )
    db_connection.execute(
        text(
            "INSERT INTO design_versions"
            " (id, project_id, version_number, schema_version, document, source, created_by)"
            " VALUES (:v, :p, 1, '1.0.0', '{\"a\": 1}', 'manual', :u)"
        ),
        {"v": VERSION, "p": PROJECT, "u": USER},
    )
    return db_connection


@pytest.mark.parametrize(
    "assignment",
    [
        "document = '{\"a\": 2}'",
        "version_number = 2",
        "schema_version = '2.0.0'",
        "source = 'import'",
        "message = 'edited'",
        "created_at = now() - interval '1 day'",
        "created_by = gen_random_uuid()",
    ],
)
def test_design_versions_cannot_be_updated(seeded: Connection, assignment: str) -> None:
    with pytest.raises(DBAPIError, match="immutable"), seeded.begin_nested():
        seeded.execute(text(f"UPDATE design_versions SET {assignment}"))  # noqa: S608


def test_deleting_a_user_still_works_with_versions(seeded: Connection) -> None:
    # ON DELETE SET NULL / CASCADE must not be blocked by the immutability trigger.
    seeded.execute(text("DELETE FROM users WHERE id = :u"), {"u": USER})
    remaining = seeded.execute(text("SELECT count(*) FROM design_versions")).scalar()
    assert remaining == 0  # cascaded with the project


def test_version_numbers_unique_per_project(seeded: Connection) -> None:
    with pytest.raises(IntegrityError), seeded.begin_nested():
        seeded.execute(
            text(
                "INSERT INTO design_versions"
                " (id, project_id, version_number, schema_version, document, source)"
                " VALUES (gen_random_uuid(), :p, 1, '1.0.0', '{}', 'manual')"
            ),
            {"p": PROJECT},
        )


def test_email_must_be_lowercase(db_connection: Connection) -> None:
    with pytest.raises(IntegrityError, match="email_lowercase"), db_connection.begin_nested():
        db_connection.execute(
            text(
                "INSERT INTO users"
                " (id, email, password_hash, display_name, preferred_units, status)"
                " VALUES (gen_random_uuid(), 'Upper@Example.com', 'x', 'U', 'metric', 'active')"
            )
        )


def test_enum_columns_are_checked(seeded: Connection) -> None:
    with pytest.raises(IntegrityError), seeded.begin_nested():
        seeded.execute(text("UPDATE projects SET status = 'bogus'"))


def test_floor_levels_unique_per_project(seeded: Connection) -> None:
    insert = text(
        "INSERT INTO project_floors (id, project_id, level, name, height_mm)"
        " VALUES (gen_random_uuid(), :p, 0, 'G', 3000)"
    )
    seeded.execute(insert, {"p": PROJECT})
    with pytest.raises(IntegrityError), seeded.begin_nested():
        seeded.execute(insert, {"p": PROJECT})
