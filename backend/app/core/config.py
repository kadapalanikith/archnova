"""Environment-based application settings.

All configuration comes from environment variables prefixed with ``ARCHNOVA_``
(optionally loaded from ``backend/.env``). Secrets are never hardcoded.
"""

import logging
import secrets
from functools import lru_cache
from typing import Annotated, Literal, Self

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

Environment = Literal["development", "test", "staging", "production"]

_MIN_SECRET_LENGTH = 32
logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="ARCHNOVA_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: Environment = "development"
    log_level: str = "INFO"
    api_prefix: str = "/api/v1"
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3100", "http://localhost:8181"]
    )
    database_url: str | None = None
    redis_url: str | None = None
    app_base_url: str = "http://localhost:8081"

    # Authentication
    jwt_secret: SecretStr | None = None
    jwt_issuer: str = "archnova"
    access_token_ttl_seconds: int = Field(default=900, ge=60, le=3600)
    refresh_token_ttl_days: int = Field(default=30, ge=1, le=90)
    password_reset_ttl_minutes: int = Field(default=30, ge=5, le=1440)

    # Largest accepted request body. Design documents are the biggest payloads.
    max_request_bytes: int = Field(default=5 * 1024 * 1024, ge=1024)

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("cors_origins")
    @classmethod
    def _reject_wildcard(cls, value: list[str]) -> list[str]:
        # Wildcard origins are rejected everywhere: auth uses credentials, and
        # browsers refuse "*" with credentials anyway.
        if "*" in value:
            raise ValueError("Wildcard CORS origin is not allowed; list explicit origins.")
        return value

    @field_validator("jwt_secret", mode="before")
    @classmethod
    def _empty_secret_is_unset(cls, value: object) -> object:
        return None if value == "" else value

    @model_validator(mode="after")
    def _secrets_required_outside_development(self) -> Self:
        deployed = self.env in ("staging", "production")
        secret = self.jwt_secret.get_secret_value() if self.jwt_secret else ""
        if deployed and len(secret) < _MIN_SECRET_LENGTH:
            raise ValueError(
                f"ARCHNOVA_JWT_SECRET must be set to at least {_MIN_SECRET_LENGTH} "
                f"characters when ARCHNOVA_ENV={self.env}"
            )
        if deployed and not self.database_url:
            raise ValueError(f"ARCHNOVA_DATABASE_URL is required when ARCHNOVA_ENV={self.env}")
        if self.jwt_secret is None:
            # Development/test only: an ephemeral key. Tokens stop working on restart.
            logger.warning("ARCHNOVA_JWT_SECRET is not set; using an ephemeral signing key.")
            self.jwt_secret = SecretStr(secrets.token_urlsafe(48))
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
