from fastapi import APIRouter, status

from app.api.deps import AuthServiceDep, Client, CurrentPrincipal
from app.models import User
from app.schemas.auth import (
    AuthResponse,
    ChangePasswordRequest,
    LoginRequest,
    LogoutRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPair,
    UpdateProfileRequest,
    UserOut,
)

router = APIRouter(prefix="/auth", tags=["auth"])
me_router = APIRouter(prefix="/me", tags=["account"])


def user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        preferred_units=user.preferred_units,
        email_verified=user.email_verified_at is not None,
        created_at=user.created_at,
    )


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, auth: AuthServiceDep, client: Client) -> AuthResponse:
    user, tokens = auth.register(
        email=body.email, password=body.password, display_name=body.display_name, client=client
    )
    return AuthResponse(user=user_out(user), tokens=tokens)


@router.post("/login", response_model=AuthResponse)
def login(body: LoginRequest, auth: AuthServiceDep, client: Client) -> AuthResponse:
    user, tokens = auth.login(email=body.email, password=body.password, client=client)
    return AuthResponse(user=user_out(user), tokens=tokens)


@router.post("/refresh", response_model=TokenPair)
def refresh(body: RefreshRequest, auth: AuthServiceDep) -> TokenPair:
    return auth.refresh(body.refresh_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(body: LogoutRequest, auth: AuthServiceDep) -> None:
    auth.logout(body.refresh_token)


@router.post("/logout-all", status_code=status.HTTP_204_NO_CONTENT)
def logout_all(principal: CurrentPrincipal, auth: AuthServiceDep) -> None:
    auth.revoke_sessions(principal.user.id)
    auth.db.commit()


@router.post("/password-reset/request", status_code=status.HTTP_202_ACCEPTED)
def request_password_reset(body: PasswordResetRequest, auth: AuthServiceDep) -> None:
    """Always 202, whether or not the email has an account."""
    auth.request_password_reset(body.email)


@router.post("/password-reset/confirm", status_code=status.HTTP_204_NO_CONTENT)
def confirm_password_reset(body: PasswordResetConfirm, auth: AuthServiceDep) -> None:
    auth.confirm_password_reset(token=body.token, new_password=body.new_password)


@me_router.get("", response_model=UserOut)
def get_me(principal: CurrentPrincipal) -> UserOut:
    return user_out(principal.user)


@me_router.patch("", response_model=UserOut)
def update_me(
    body: UpdateProfileRequest, principal: CurrentPrincipal, auth: AuthServiceDep
) -> UserOut:
    user = principal.user
    if body.display_name is not None:
        user.display_name = body.display_name.strip()
    if body.preferred_units is not None:
        user.preferred_units = body.preferred_units
    auth.db.commit()
    auth.db.refresh(user)
    return user_out(user)


@me_router.post("/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    body: ChangePasswordRequest, principal: CurrentPrincipal, auth: AuthServiceDep
) -> None:
    """Change password; signs out every other session."""
    auth.change_password(principal, current=body.current_password, new=body.new_password)
