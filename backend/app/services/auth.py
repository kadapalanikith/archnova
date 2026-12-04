"""Registration, sign-in, sessions and password management."""

import logging
import uuid
from dataclasses import dataclass
from datetime import timedelta
from urllib.parse import urlencode

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError, ConflictError, UnauthorizedError
from app.core.security import (
    InvalidAccessTokenError,
    create_access_token,
    decode_access_token,
    hash_password,
    hash_token,
    new_opaque_token,
    password_needs_rehash,
    utcnow,
    verify_password,
)
from app.integrations.email import EmailMessage, EmailSender
from app.models import AuthSession, PasswordResetToken, User, UserStatus
from app.schemas.auth import TokenPair, normalise_email

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ClientInfo:
    user_agent: str | None = None
    ip_address: str | None = None


@dataclass(frozen=True)
class Principal:
    """The authenticated caller: the user and the session their token belongs to."""

    user: User
    session: AuthSession


class AuthService:
    def __init__(self, db: Session, settings: Settings, email_sender: EmailSender) -> None:
        self.db = db
        self.settings = settings
        self.email_sender = email_sender

    @property
    def _secret(self) -> str:
        if self.settings.jwt_secret is None:  # Settings always fills it in
            raise RuntimeError("JWT secret is not configured")
        return self.settings.jwt_secret.get_secret_value()

    # --- registration and sign-in ---------------------------------------------

    def register(
        self, *, email: str, password: str, display_name: str, client: ClientInfo
    ) -> tuple[User, TokenPair]:
        user = User(
            email=normalise_email(email),
            password_hash=hash_password(password),
            display_name=display_name.strip(),
        )
        self.db.add(user)
        try:
            self.db.flush()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError(
                "An account with this email already exists.", code="email_taken"
            ) from exc
        tokens = self._start_session(user, client)
        self.db.commit()
        return user, tokens

    def login(self, *, email: str, password: str, client: ClientInfo) -> tuple[User, TokenPair]:
        user = self.db.scalars(
            select(User).where(User.email == normalise_email(email))
        ).one_or_none()
        ok = verify_password(password, user.password_hash if user else None)
        if user is None or not ok or user.status is not UserStatus.ACTIVE:
            raise UnauthorizedError("Email or password is incorrect.", code="invalid_credentials")
        if password_needs_rehash(user.password_hash):
            user.password_hash = hash_password(password)
        tokens = self._start_session(user, client)
        self.db.commit()
        return user, tokens

    # --- sessions ----------------------------------------------------------------

    def _start_session(self, user: User, client: ClientInfo) -> TokenPair:
        refresh_token = new_opaque_token()
        session = AuthSession(
            user_id=user.id,
            refresh_token_hash=hash_token(refresh_token),
            expires_at=utcnow() + timedelta(days=self.settings.refresh_token_ttl_days),
            user_agent=(client.user_agent or "")[:255] or None,
            ip_address=client.ip_address,
        )
        self.db.add(session)
        self.db.flush()
        return self._token_pair(user.id, session, refresh_token)

    def _token_pair(
        self, user_id: uuid.UUID, session: AuthSession, refresh_token: str
    ) -> TokenPair:
        access_token, access_expires = create_access_token(
            user_id=user_id,
            session_id=session.id,
            secret=self._secret,
            issuer=self.settings.jwt_issuer,
            ttl=timedelta(seconds=self.settings.access_token_ttl_seconds),
        )
        return TokenPair(
            access_token=access_token,
            access_token_expires_at=access_expires,
            refresh_token=refresh_token,
            refresh_token_expires_at=session.expires_at,
        )

    def refresh(self, refresh_token: str) -> TokenPair:
        """Rotate a refresh token. Replaying an already-rotated token revokes the session."""
        token_hash = hash_token(refresh_token)
        session = self.db.scalars(
            select(AuthSession)
            .where(AuthSession.refresh_token_hash == token_hash)
            .with_for_update()
        ).one_or_none()
        if session is None:
            replayed = self.db.scalars(
                select(AuthSession)
                .where(AuthSession.previous_token_hash == token_hash)
                .with_for_update()
            ).one_or_none()
            if replayed is not None and replayed.revoked_at is None:
                logger.warning("refresh token reuse detected; revoking session %s", replayed.id)
                replayed.revoked_at = utcnow()
                self.db.commit()
            raise UnauthorizedError("Refresh token is invalid.", code="invalid_refresh_token")
        now = utcnow()
        if (
            session.revoked_at is not None
            or session.expires_at <= now
            or session.user.status is not UserStatus.ACTIVE
        ):
            raise UnauthorizedError("Refresh token is invalid.", code="invalid_refresh_token")
        new_token = new_opaque_token()
        session.previous_token_hash = token_hash
        session.refresh_token_hash = hash_token(new_token)
        session.last_used_at = now
        pair = self._token_pair(session.user_id, session, new_token)
        self.db.commit()
        return pair

    def logout(self, refresh_token: str) -> None:
        """Revoke the session that owns this refresh token. Idempotent."""
        session = self.db.scalars(
            select(AuthSession).where(AuthSession.refresh_token_hash == hash_token(refresh_token))
        ).one_or_none()
        if session is not None and session.revoked_at is None:
            session.revoked_at = utcnow()
            self.db.commit()

    def revoke_sessions(
        self, user_id: uuid.UUID, *, except_session: uuid.UUID | None = None
    ) -> None:
        query = update(AuthSession).where(
            AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None)
        )
        if except_session is not None:
            query = query.where(AuthSession.id != except_session)
        self.db.execute(query.values(revoked_at=utcnow()))

    def authenticate(self, access_token: str) -> Principal:
        try:
            claims = decode_access_token(
                access_token, secret=self._secret, issuer=self.settings.jwt_issuer
            )
        except InvalidAccessTokenError as exc:
            raise UnauthorizedError(
                "Access token is invalid or expired.", code="invalid_token"
            ) from exc
        row = self.db.execute(
            select(AuthSession, User)
            .join(User, User.id == AuthSession.user_id)
            .where(AuthSession.id == claims.session_id, User.id == claims.user_id)
        ).one_or_none()
        if row is None:
            raise UnauthorizedError("Access token is invalid or expired.", code="invalid_token")
        session, user = row
        if (
            session.revoked_at is not None
            or session.expires_at <= utcnow()
            or user.status is not UserStatus.ACTIVE
        ):
            raise UnauthorizedError("Session has ended.", code="session_ended")
        return Principal(user=user, session=session)

    # --- passwords ------------------------------------------------------------------

    def change_password(self, principal: Principal, *, current: str, new: str) -> None:
        user = principal.user
        if not verify_password(current, user.password_hash):
            raise AppError("Current password is incorrect.", code="invalid_current_password")
        user.password_hash = hash_password(new)
        user.password_changed_at = utcnow()
        # Sign out every other device; keep the one making the change.
        self.revoke_sessions(user.id, except_session=principal.session.id)
        self.db.commit()

    def request_password_reset(self, email: str) -> None:
        """Always succeeds from the caller's view, so it reveals nothing about accounts."""
        user = self.db.scalars(
            select(User).where(User.email == normalise_email(email))
        ).one_or_none()
        if user is None or user.status is not UserStatus.ACTIVE:
            return
        now = utcnow()
        # Only the newest link works.
        self.db.execute(
            update(PasswordResetToken)
            .where(PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None))
            .values(used_at=now)
        )
        token = new_opaque_token()
        self.db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hash_token(token),
                expires_at=now + timedelta(minutes=self.settings.password_reset_ttl_minutes),
            )
        )
        self.db.commit()
        link = (
            f"{self.settings.app_base_url.rstrip('/')}/reset-password?{urlencode({'token': token})}"
        )
        self.email_sender.send(
            EmailMessage(
                to=user.email,
                subject="Reset your ArchNova password",
                body=(
                    f"Use this link to choose a new password. It expires in "
                    f"{self.settings.password_reset_ttl_minutes} minutes and works once.\n\n"
                    f"{link}\n\nIf you did not ask for this, you can ignore this email."
                ),
            )
        )

    def confirm_password_reset(self, *, token: str, new_password: str) -> None:
        reset = self.db.scalars(
            select(PasswordResetToken)
            .where(PasswordResetToken.token_hash == hash_token(token))
            .with_for_update()
        ).one_or_none()
        now = utcnow()
        if reset is None or reset.used_at is not None or reset.expires_at <= now:
            raise AppError("This reset link is invalid or has expired.", code="invalid_reset_token")
        user = self.db.get_one(User, reset.user_id)
        user.password_hash = hash_password(new_password)
        user.password_changed_at = now
        reset.used_at = now
        self.revoke_sessions(user.id)
        self.db.commit()
