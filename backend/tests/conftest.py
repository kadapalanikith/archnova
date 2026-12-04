"""Shared fixtures.

Database tests run against a real PostgreSQL (the docker-compose service):
a throwaway database ``archnova_test`` is created per test session and migrated
with Alembic (so the migrations are exercised too). Each test runs inside a
transaction that is rolled back afterwards.

Override the server with ARCHNOVA_TEST_DATABASE_URL.
"""

import copy
import json
import os
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import Connection, Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.integrations.email import CapturingSender
from app.main import create_app

BACKEND = Path(__file__).resolve().parents[1]
FIXTURES = BACKEND.parent / "packages" / "design-schema" / "fixtures"
TEST_DATABASE_URL = os.environ.get(
    "ARCHNOVA_TEST_DATABASE_URL",
    "postgresql+psycopg://archnova:archnova@127.0.0.1:5433/archnova_test",
)
PASSWORD = "correct horse battery staple"


def load_fixture(name: str = "two-storey-rectangular.v1.json") -> dict[str, Any]:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


@pytest.fixture
def reference_design() -> dict[str, Any]:
    """A fresh, mutable copy of the reference two-storey design."""
    return copy.deepcopy(load_fixture())


# --- database ---------------------------------------------------------------


def _admin_engine(url: str) -> Engine:
    return create_engine(
        make_url(url).set(database="postgres"),
        isolation_level="AUTOCOMMIT",
        connect_args={"connect_timeout": 5},
    )


def recreate_database(url: str) -> None:
    name = make_url(url).database
    admin = _admin_engine(url)
    try:
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
            conn.execute(text(f'CREATE DATABASE "{name}"'))
    except OperationalError as exc:
        pytest.exit(
            f"PostgreSQL is not reachable for tests ({exc.orig}). "
            "Start it with `pnpm infra:up` or set ARCHNOVA_TEST_DATABASE_URL.",
            returncode=2,
        )
    finally:
        admin.dispose()


def drop_database(url: str) -> None:
    admin = _admin_engine(url)
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{make_url(url).database}" WITH (FORCE)'))
    admin.dispose()


def alembic_config(url: str) -> Config:
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "migrations"))
    config.set_main_option(
        "sqlalchemy.url", make_url(url).render_as_string(hide_password=False).replace("%", "%%")
    )
    config.attributes["configure_logger"] = False
    return config


@pytest.fixture(scope="session")
def db_engine() -> Iterator[Engine]:
    recreate_database(TEST_DATABASE_URL)
    command.upgrade(alembic_config(TEST_DATABASE_URL), "head")
    engine = create_engine(TEST_DATABASE_URL, connect_args={"connect_timeout": 5})
    yield engine
    engine.dispose()
    drop_database(TEST_DATABASE_URL)


@pytest.fixture
def db_connection(db_engine: Engine) -> Iterator[Connection]:
    connection = db_engine.connect()
    transaction = connection.begin()
    yield connection
    transaction.rollback()
    connection.close()


@pytest.fixture
def session_factory(db_connection: Connection) -> sessionmaker[Session]:
    # Service-level commits become savepoint releases inside the test transaction.
    return sessionmaker(
        bind=db_connection,
        join_transaction_mode="create_savepoint",
        autoflush=False,
        expire_on_commit=False,
    )


@pytest.fixture
def db(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    session = session_factory()
    yield session
    session.close()


# --- application ----------------------------------------------------------------


@pytest.fixture
def settings() -> Settings:
    return Settings(
        env="test",
        jwt_secret=SecretStr("test-secret-" + "x" * 40),
        cors_origins=["http://localhost:3100"],
        max_request_bytes=512 * 1024,
    )


@pytest.fixture
def outbox() -> CapturingSender:
    return CapturingSender()


@pytest.fixture
def client(
    settings: Settings, session_factory: sessionmaker[Session], outbox: CapturingSender
) -> TestClient:
    app = create_app(settings, session_factory=session_factory, email_sender=outbox)
    return TestClient(app, raise_server_exceptions=False)


@dataclass
class AuthedUser:
    id: str
    email: str
    password: str
    access_token: str
    refresh_token: str

    @property
    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.access_token}"}


def register_user(client: TestClient, email: str, password: str = PASSWORD) -> AuthedUser:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "displayName": email.split("@")[0]},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return AuthedUser(
        id=body["user"]["id"],
        email=email,
        password=password,
        access_token=body["tokens"]["accessToken"],
        refresh_token=body["tokens"]["refreshToken"],
    )


@pytest.fixture
def alice(client: TestClient) -> AuthedUser:
    return register_user(client, "alice@example.com")


@pytest.fixture
def bob(client: TestClient) -> AuthedUser:
    return register_user(client, "bob@example.com")


def create_project(client: TestClient, user: AuthedUser, name: str = "My house") -> dict[str, Any]:
    response = client.post("/api/v1/projects", json={"name": name}, headers=user.headers)
    assert response.status_code == 201, response.text
    return response.json()


def save_version(
    client: TestClient,
    user: AuthedUser,
    project_id: str,
    document: dict[str, Any],
    base: str | None,
    **extra: Any,
) -> Any:
    return client.post(
        f"/api/v1/projects/{project_id}/versions",
        json={"baseVersionId": base, "document": document, **extra},
        headers=user.headers,
    )
