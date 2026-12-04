"""Unit tests for password hashing and token primitives (no database)."""

import uuid
from datetime import timedelta

import jwt
import pytest

from app.core.security import (
    InvalidAccessTokenError,
    create_access_token,
    decode_access_token,
    hash_password,
    hash_token,
    new_opaque_token,
    verify_password,
)

SECRET = "s" * 48


def test_password_hash_is_argon2id_and_salted() -> None:
    a, b = hash_password("pa55word-long"), hash_password("pa55word-long")
    assert a.startswith("$argon2id$")
    assert a != b
    assert verify_password("pa55word-long", a)
    assert not verify_password("wrong-password", a)


def test_verify_without_account_is_false() -> None:
    assert verify_password("anything", None) is False


def test_verify_with_garbage_hash_is_false() -> None:
    assert verify_password("anything", "not-a-hash") is False


def test_opaque_tokens_are_random_and_hashed() -> None:
    a, b = new_opaque_token(), new_opaque_token()
    assert a != b and len(a) >= 40
    assert hash_token(a) == hash_token(a)
    assert len(hash_token(a)) == 64 and hash_token(a) != a


def _token(**overrides: object) -> str:
    token, _ = create_access_token(
        user_id=uuid.uuid4(),
        session_id=uuid.uuid4(),
        secret=SECRET,
        issuer="archnova",
        ttl=timedelta(minutes=5),
    )
    if not overrides:
        return token
    payload = jwt.decode(token, options={"verify_signature": False})  # pyright: ignore[reportUnknownMemberType]
    payload.update(overrides)
    return jwt.encode(payload, SECRET, algorithm="HS256")  # pyright: ignore[reportUnknownMemberType]


def test_access_token_round_trip() -> None:
    user_id, session_id = uuid.uuid4(), uuid.uuid4()
    token, _ = create_access_token(
        user_id=user_id,
        session_id=session_id,
        secret=SECRET,
        issuer="archnova",
        ttl=timedelta(minutes=5),
    )
    claims = decode_access_token(token, secret=SECRET, issuer="archnova")
    assert (claims.user_id, claims.session_id) == (user_id, session_id)


def test_expired_access_token_rejected() -> None:
    token, _ = create_access_token(
        user_id=uuid.uuid4(),
        session_id=uuid.uuid4(),
        secret=SECRET,
        issuer="archnova",
        ttl=timedelta(seconds=-1),
    )
    with pytest.raises(InvalidAccessTokenError):
        decode_access_token(token, secret=SECRET, issuer="archnova")


@pytest.mark.parametrize(
    "token",
    [
        pytest.param(lambda: _token()[:-2] + "xx", id="tampered-signature"),
        pytest.param(lambda: _token(typ="refresh"), id="wrong-type"),
        pytest.param(lambda: _token(iss="someone-else"), id="wrong-issuer"),
        pytest.param(lambda: _token(aud="other-api"), id="wrong-audience"),
        pytest.param(lambda: _token(sub="not-a-uuid"), id="bad-subject"),
        pytest.param(lambda: "not.a.jwt", id="garbage"),
    ],
)
def test_invalid_access_tokens_rejected(token: object) -> None:
    with pytest.raises(InvalidAccessTokenError):
        decode_access_token(token(), secret=SECRET, issuer="archnova")  # type: ignore[operator]


def test_token_signed_with_other_secret_rejected() -> None:
    with pytest.raises(InvalidAccessTokenError):
        decode_access_token(_token(), secret="t" * 48, issuer="archnova")


def test_none_algorithm_rejected() -> None:
    payload = jwt.decode(_token(), options={"verify_signature": False})  # pyright: ignore[reportUnknownMemberType]
    unsigned = jwt.encode(payload, key=None, algorithm="none")  # pyright: ignore[reportArgumentType, reportUnknownMemberType]
    with pytest.raises(InvalidAccessTokenError):
        decode_access_token(unsigned, secret=SECRET, issuer="archnova")
