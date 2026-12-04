"""Migrations apply, roll back and re-apply, and match the models exactly."""

from collections.abc import Iterator

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect
from sqlalchemy.engine import make_url

from app.core.database import Base
from tests.conftest import TEST_DATABASE_URL, alembic_config, drop_database, recreate_database

MIGRATION_DB = make_url(TEST_DATABASE_URL).set(database="archnova_migration_test")
URL = MIGRATION_DB.render_as_string(hide_password=False)


@pytest.fixture
def empty_database() -> Iterator[str]:
    recreate_database(URL)
    yield URL
    drop_database(URL)


def test_upgrade_downgrade_upgrade(empty_database: str) -> None:
    config = alembic_config(empty_database)
    engine = create_engine(empty_database)
    try:
        command.upgrade(config, "head")
        tables = set(inspect(engine).get_table_names())
        assert set(Base.metadata.tables) <= tables

        command.downgrade(config, "base")
        assert set(inspect(engine).get_table_names()) <= {"alembic_version"}

        command.upgrade(config, "head")
        with engine.connect() as conn:
            diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
        assert diff == [], f"models and migrations differ: {diff}"
    finally:
        engine.dispose()
