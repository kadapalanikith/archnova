"""Password hashing and token primitives.

* Passwords: Argon2id (argon2-cffi defaults, RFC 9106 low-memory profile).
* Access tokens: short-lived HS256 JWTs carrying the user id and session id.
  Every request also checks that the session is still active, so logout and
  password changes take effect immediately.
* Refresh and password-reset tokens: random opaque strings; only their
  SHA-256 hashes are stored.
"""

import hashlib
import hmac
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

_hasher = PasswordHasher()
# Verifying against this when the account does not exist keeps login timing
# similar for known and unknown emails.
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(16))
_ALGORITHM = "HS256"
_AUDIENCE = "archnova-api"


def utcnow() -> datetime:
    return datetime.now(UTC)


# --- passwords --------------------------------------------------------------


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    """Constant-work check; ``password_hash=None`` means "no such user"."""
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (VerificationError, InvalidHashError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


# --- opaque tokens ------------------------------------------------------------


def new_opaque_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def tokens_equal(a: str, b: str) -> bool:
    return hmac.compare_digest(a, b)


# --- access tokens -----------------------------------------------------------


class InvalidAccessTokenError(Exception):
    pass


@dataclass(frozen=True)
class AccessClaims:
    user_id: uuid.UUID
    session_id: uuid.UUID
    expires_at: datetime


def create_access_token(
    *, user_id: uuid.UUID, session_id: uuid.UUID, secret: str, issuer: str, ttl: timedelta
) -> tuple[str, datetime]:
    now = utcnow()
    expires_at = now + ttl
    payload = {
        "sub": str(user_id),
        "sid": str(session_id),
        "iss": issuer,
        "aud": _AUDIENCE,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "typ": "access",
    }
    # PyJWT types keys with optional `cryptography` classes (not installed), hence the ignores.
    token = jwt.encode(payload, secret, algorithm=_ALGORITHM)  # pyright: ignore[reportUnknownMemberType]
    return token, expires_at


def decode_access_token(token: str, *, secret: str, issuer: str) -> AccessClaims:
    try:
        payload = jwt.decode(  # pyright: ignore[reportUnknownMemberType]
            token,
            secret,
            algorithms=[_ALGORITHM],
            audience=_AUDIENCE,
            issuer=issuer,
            options={"require": ["sub", "sid", "exp", "iat", "iss", "aud"]},
        )
        if payload.get("typ") != "access":
            raise InvalidAccessTokenError("not an access token")
        return AccessClaims(
            user_id=uuid.UUID(payload["sub"]),
            session_id=uuid.UUID(payload["sid"]),
            expires_at=datetime.fromtimestamp(payload["exp"], UTC),
        )
    except (jwt.PyJWTError, ValueError, KeyError) as exc:
        raise InvalidAccessTokenError(str(exc)) from exc
