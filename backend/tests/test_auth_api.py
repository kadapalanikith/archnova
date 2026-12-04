"""Registration, login, sessions, password change and reset."""

from datetime import timedelta
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.security import utcnow
from app.integrations.email import CapturingSender
from app.models import AuthSession, PasswordResetToken, User, UserStatus
from tests.conftest import PASSWORD, AuthedUser, register_user

API = "/api/v1"


def login(client: TestClient, email: str, password: str = PASSWORD):
    return client.post(f"{API}/auth/login", json={"email": email, "password": password})


# --- registration -------------------------------------------------------------


def test_register_returns_user_and_tokens(client: TestClient) -> None:
    response = client.post(
        f"{API}/auth/register",
        json={"email": "  New.User@Example.COM ", "password": PASSWORD, "displayName": "New"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["user"]["email"] == "new.user@example.com"
    assert body["user"]["displayName"] == "New"
    assert body["user"]["emailVerified"] is False
    assert body["tokens"]["tokenType"] == "bearer"
    assert "password" not in response.text.lower().replace("passwordchanged", "")


def test_password_is_stored_hashed(client: TestClient, alice: AuthedUser, db: Session) -> None:
    user = db.scalars(select(User).where(User.email == alice.email)).one()
    assert user.password_hash.startswith("$argon2id$")
    assert PASSWORD not in user.password_hash


def test_duplicate_email_rejected_case_insensitively(client: TestClient, alice: AuthedUser) -> None:
    response = client.post(
        f"{API}/auth/register",
        json={"email": "ALICE@example.com", "password": PASSWORD, "displayName": "A2"},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "email_taken"


def test_weak_passwords_rejected(client: TestClient) -> None:
    for password in ["Qz7#k", "          Qz", "zzzzzzzzzzzz", "Qz7#" * 33]:
        response = client.post(
            f"{API}/auth/register",
            json={"email": "weak@example.com", "password": password, "displayName": "W"},
        )
        assert response.status_code == 422, password
        error = response.json()["error"]
        assert error["code"] == "validation_error"
        assert password not in response.text  # inputs are never echoed


def test_invalid_email_rejected(client: TestClient) -> None:
    response = client.post(
        f"{API}/auth/register",
        json={"email": "not-an-email", "password": PASSWORD, "displayName": "X"},
    )
    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["loc"] == ["body", "email"]


def test_unknown_fields_rejected(client: TestClient) -> None:
    response = client.post(
        f"{API}/auth/register",
        json={"email": "x@example.com", "password": PASSWORD, "displayName": "X", "isAdmin": True},
    )
    assert response.status_code == 422


# --- login ------------------------------------------------------------------------


def test_login_success(client: TestClient, alice: AuthedUser) -> None:
    response = login(client, "Alice@Example.com")
    assert response.status_code == 200
    assert response.json()["user"]["id"] == alice.id


def test_wrong_password_and_unknown_email_are_indistinguishable(
    client: TestClient, alice: AuthedUser
) -> None:
    wrong = login(client, alice.email, "not the password")
    unknown = login(client, "nobody@example.com")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert wrong.json()["error"]["code"] == "invalid_credentials"


def test_disabled_user_cannot_login_or_use_tokens(
    client: TestClient, alice: AuthedUser, db: Session
) -> None:
    db.execute(update(User).where(User.email == alice.email).values(status=UserStatus.DISABLED))
    db.commit()
    assert login(client, alice.email).status_code == 401
    assert client.get(f"{API}/me", headers=alice.headers).status_code == 401


# --- access tokens ------------------------------------------------------------------


def test_me_requires_authentication(client: TestClient) -> None:
    response = client.get(f"{API}/me")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert response.json()["error"]["code"] == "unauthorized"


def test_garbage_bearer_token_rejected(client: TestClient) -> None:
    response = client.get(f"{API}/me", headers={"Authorization": "Bearer nonsense"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_token"


def test_me_returns_profile(client: TestClient, alice: AuthedUser) -> None:
    response = client.get(f"{API}/me", headers=alice.headers)
    assert response.status_code == 200
    assert response.json()["email"] == alice.email


def test_update_profile(client: TestClient, alice: AuthedUser) -> None:
    response = client.patch(
        f"{API}/me",
        json={"displayName": "Alice Architect", "preferredUnits": "imperial"},
        headers=alice.headers,
    )
    assert response.status_code == 200
    assert response.json()["displayName"] == "Alice Architect"
    assert response.json()["preferredUnits"] == "imperial"
    # Email cannot be changed through the profile endpoint.
    response = client.patch(f"{API}/me", json={"email": "x@y.co"}, headers=alice.headers)
    assert response.status_code == 422


# --- refresh rotation -----------------------------------------------------------------


def test_refresh_rotates_tokens(client: TestClient, alice: AuthedUser) -> None:
    response = client.post(f"{API}/auth/refresh", json={"refreshToken": alice.refresh_token})
    assert response.status_code == 200
    tokens = response.json()
    assert tokens["refreshToken"] != alice.refresh_token
    new_headers = {"Authorization": f"Bearer {tokens['accessToken']}"}
    assert client.get(f"{API}/me", headers=new_headers).status_code == 200


def test_refresh_token_reuse_revokes_session(client: TestClient, alice: AuthedUser) -> None:
    first = client.post(f"{API}/auth/refresh", json={"refreshToken": alice.refresh_token}).json()
    # Replaying the rotated-out token is treated as theft...
    replay = client.post(f"{API}/auth/refresh", json={"refreshToken": alice.refresh_token})
    assert replay.status_code == 401
    # ...and the whole session is revoked, including the newest tokens.
    assert (
        client.post(f"{API}/auth/refresh", json={"refreshToken": first["refreshToken"]}).status_code
        == 401
    )
    headers = {"Authorization": f"Bearer {first['accessToken']}"}
    assert client.get(f"{API}/me", headers=headers).json()["error"]["code"] == "session_ended"


def test_unknown_refresh_token_rejected(client: TestClient) -> None:
    response = client.post(f"{API}/auth/refresh", json={"refreshToken": "made-up"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_refresh_token"


def test_expired_session_cannot_refresh_or_authenticate(
    client: TestClient, alice: AuthedUser, db: Session
) -> None:
    db.execute(update(AuthSession).values(expires_at=utcnow() - timedelta(seconds=1)))
    db.commit()
    assert (
        client.post(f"{API}/auth/refresh", json={"refreshToken": alice.refresh_token}).status_code
        == 401
    )
    assert client.get(f"{API}/me", headers=alice.headers).status_code == 401


# --- logout ---------------------------------------------------------------------------


def test_logout_ends_session_immediately(client: TestClient, alice: AuthedUser) -> None:
    response = client.post(f"{API}/auth/logout", json={"refreshToken": alice.refresh_token})
    assert response.status_code == 204
    # The access token is still unexpired, but its session is gone.
    assert client.get(f"{API}/me", headers=alice.headers).status_code == 401
    assert (
        client.post(f"{API}/auth/refresh", json={"refreshToken": alice.refresh_token}).status_code
        == 401
    )
    # Logging out twice is harmless.
    again = client.post(f"{API}/auth/logout", json={"refreshToken": alice.refresh_token})
    assert again.status_code == 204


def test_logout_all_ends_every_session(client: TestClient, alice: AuthedUser) -> None:
    second = login(client, alice.email).json()["tokens"]
    assert client.post(f"{API}/auth/logout-all", headers=alice.headers).status_code == 204
    assert client.get(f"{API}/me", headers=alice.headers).status_code == 401
    other = {"Authorization": f"Bearer {second['accessToken']}"}
    assert client.get(f"{API}/me", headers=other).status_code == 401


# --- password change ----------------------------------------------------------------------


def test_change_password_signs_out_other_sessions(client: TestClient, alice: AuthedUser) -> None:
    other = login(client, alice.email).json()["tokens"]
    response = client.post(
        f"{API}/me/password",
        json={"currentPassword": PASSWORD, "newPassword": "a brand new passphrase"},
        headers=alice.headers,
    )
    assert response.status_code == 204
    assert client.get(f"{API}/me", headers=alice.headers).status_code == 200  # this device stays
    other_headers = {"Authorization": f"Bearer {other['accessToken']}"}
    assert client.get(f"{API}/me", headers=other_headers).status_code == 401
    assert login(client, alice.email).status_code == 401
    assert login(client, alice.email, "a brand new passphrase").status_code == 200


def test_change_password_requires_current_password(client: TestClient, alice: AuthedUser) -> None:
    response = client.post(
        f"{API}/me/password",
        json={"currentPassword": "wrong wrong wrong", "newPassword": "a brand new passphrase"},
        headers=alice.headers,
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_current_password"


# --- password reset -------------------------------------------------------------------------


def _reset_token(outbox: CapturingSender) -> str:
    link = next(line for line in outbox.outbox[-1].body.splitlines() if "reset-password" in line)
    return parse_qs(urlparse(link).query)["token"][0]


def test_password_reset_flow(
    client: TestClient, alice: AuthedUser, outbox: CapturingSender
) -> None:
    response = client.post(f"{API}/auth/password-reset/request", json={"email": alice.email})
    assert response.status_code == 202
    assert outbox.outbox[-1].to == alice.email
    token = _reset_token(outbox)

    response = client.post(
        f"{API}/auth/password-reset/confirm",
        json={"token": token, "newPassword": "reset to this passphrase"},
    )
    assert response.status_code == 204
    # Old sessions are signed out; the new password works; the link is single-use.
    assert client.get(f"{API}/me", headers=alice.headers).status_code == 401
    assert login(client, alice.email, "reset to this passphrase").status_code == 200
    reuse = client.post(
        f"{API}/auth/password-reset/confirm",
        json={"token": token, "newPassword": "another passphrase!!"},
    )
    assert reuse.status_code == 400
    assert reuse.json()["error"]["code"] == "invalid_reset_token"


def test_password_reset_for_unknown_email_looks_the_same(
    client: TestClient, outbox: CapturingSender
) -> None:
    response = client.post(f"{API}/auth/password-reset/request", json={"email": "no@example.com"})
    assert response.status_code == 202
    assert outbox.outbox == []


def test_only_the_newest_reset_link_works(
    client: TestClient, alice: AuthedUser, outbox: CapturingSender
) -> None:
    client.post(f"{API}/auth/password-reset/request", json={"email": alice.email})
    first = _reset_token(outbox)
    client.post(f"{API}/auth/password-reset/request", json={"email": alice.email})
    response = client.post(
        f"{API}/auth/password-reset/confirm",
        json={"token": first, "newPassword": "reset to this passphrase"},
    )
    assert response.status_code == 400


def test_expired_reset_link_rejected(
    client: TestClient, alice: AuthedUser, outbox: CapturingSender, db: Session
) -> None:
    client.post(f"{API}/auth/password-reset/request", json={"email": alice.email})
    db.execute(update(PasswordResetToken).values(expires_at=utcnow() - timedelta(seconds=1)))
    db.commit()
    response = client.post(
        f"{API}/auth/password-reset/confirm",
        json={"token": _reset_token(outbox), "newPassword": "reset to this passphrase"},
    )
    assert response.status_code == 400


def test_reset_tokens_are_stored_hashed(
    client: TestClient, alice: AuthedUser, outbox: CapturingSender, db: Session
) -> None:
    client.post(f"{API}/auth/password-reset/request", json={"email": alice.email})
    stored = db.scalars(select(PasswordResetToken.token_hash)).all()
    assert _reset_token(outbox) not in stored


def test_register_second_user_independent(client: TestClient, alice: AuthedUser) -> None:
    bob = register_user(client, "bob2@example.com")
    assert bob.id != alice.id
