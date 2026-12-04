import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, EmailStr, Field

from app.models import PreferredUnits
from app.schemas.common import APIModel

PASSWORD_MIN_LENGTH = 10
PASSWORD_MAX_LENGTH = 128  # bounds hashing cost per request


def _check_password(value: str) -> str:
    if not value.strip():
        raise ValueError("password cannot be only whitespace")
    if len(set(value)) < 4:
        raise ValueError("password is too repetitive")
    return value


NewPassword = Annotated[
    str,
    Field(min_length=PASSWORD_MIN_LENGTH, max_length=PASSWORD_MAX_LENGTH),
    AfterValidator(_check_password),
]
# Existing passwords are only length-capped: rules may tighten after they were set.
ExistingPassword = Annotated[str, Field(min_length=1, max_length=PASSWORD_MAX_LENGTH)]
DisplayName = Annotated[str, Field(min_length=1, max_length=80)]


def normalise_email(email: str) -> str:
    return email.strip().lower()


class RegisterRequest(APIModel):
    email: EmailStr
    password: NewPassword
    display_name: DisplayName


class LoginRequest(APIModel):
    email: EmailStr
    password: ExistingPassword


class RefreshRequest(APIModel):
    refresh_token: str = Field(min_length=1, max_length=256)


class LogoutRequest(RefreshRequest):
    pass


class PasswordResetRequest(APIModel):
    email: EmailStr


class PasswordResetConfirm(APIModel):
    token: str = Field(min_length=1, max_length=256)
    new_password: NewPassword


class ChangePasswordRequest(APIModel):
    current_password: ExistingPassword
    new_password: NewPassword


class UserOut(APIModel):
    id: uuid.UUID
    email: str
    display_name: str
    preferred_units: PreferredUnits
    email_verified: bool
    created_at: datetime


class UpdateProfileRequest(APIModel):
    display_name: DisplayName | None = None
    preferred_units: PreferredUnits | None = None


class TokenPair(APIModel):
    token_type: Literal["bearer"] = "bearer"  # noqa: S105  (OAuth token type, not a secret)
    access_token: str
    access_token_expires_at: datetime
    refresh_token: str
    refresh_token_expires_at: datetime


class AuthResponse(APIModel):
    user: UserOut
    tokens: TokenPair
