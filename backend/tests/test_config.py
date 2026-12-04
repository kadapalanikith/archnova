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
