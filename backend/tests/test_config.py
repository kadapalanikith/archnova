from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import Settings


@pytest.fixture(autouse=True)
def _isolate_from_local_env_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    # Settings reads ".env" relative to the working directory; make sure a
    # developer's local backend/.env cannot influence these tests.
    monkeypatch.chdir(tmp_path)


def test_cors_origins_parsed_from_comma_separated_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ARCHNOVA_CORS_ORIGINS", "http://a.test, http://b.test ,")
    assert Settings().cors_origins == ["http://a.test", "http://b.test"]


def test_wildcard_cors_origin_rejected() -> None:
    with pytest.raises(ValidationError, match="Wildcard"):
        Settings(cors_origins=["*"])


def test_unknown_environment_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ARCHNOVA_ENV", "prod")
    with pytest.raises(ValidationError):
        Settings()


def test_jwt_secret_required_in_production() -> None:
    with pytest.raises(ValidationError, match="ARCHNOVA_JWT_SECRET"):
        Settings(env="production", database_url="postgresql+psycopg://u:p@h/db")


def test_short_jwt_secret_rejected_in_staging() -> None:
    with pytest.raises(ValidationError, match="at least 32"):
        Settings(
            env="staging",
            jwt_secret="too-short",  # pyright: ignore[reportArgumentType]
            database_url="postgresql+psycopg://u:p@h/db",
        )


def test_database_url_required_in_production() -> None:
    with pytest.raises(ValidationError, match="ARCHNOVA_DATABASE_URL"):
        Settings(env="production", jwt_secret="s" * 40)  # pyright: ignore[reportArgumentType]


def test_development_gets_ephemeral_secret_when_unset() -> None:
    settings = Settings(env="development", jwt_secret="")  # pyright: ignore[reportArgumentType]
    assert settings.jwt_secret is not None
    assert len(settings.jwt_secret.get_secret_value()) >= 32
