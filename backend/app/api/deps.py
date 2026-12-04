"""FastAPI dependencies shared by routes."""

from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.database import get_db
from app.core.errors import UnauthorizedError
from app.integrations.email import EmailSender
from app.services.auth import AuthService, ClientInfo, Principal
from app.services.projects import ProjectService

_bearer = HTTPBearer(auto_error=False, description="Access token from /auth/login")


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_email_sender(request: Request) -> EmailSender:
    return request.app.state.email_sender


DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_app_settings)]


def get_auth_service(
    db: DbSession,
    settings: AppSettings,
    email_sender: Annotated[EmailSender, Depends(get_email_sender)],
) -> AuthService:
    return AuthService(db, settings, email_sender)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


def get_principal(
    auth: AuthServiceDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Principal:
    if credentials is None:
        raise UnauthorizedError()
    return auth.authenticate(credentials.credentials)


CurrentPrincipal = Annotated[Principal, Depends(get_principal)]


def get_project_service(db: DbSession, principal: CurrentPrincipal) -> ProjectService:
    return ProjectService(db, principal.user)


ProjectServiceDep = Annotated[ProjectService, Depends(get_project_service)]


def get_client_info(request: Request) -> ClientInfo:
    return ClientInfo(
        user_agent=request.headers.get("user-agent"),
        ip_address=request.client.host if request.client else None,
    )


Client = Annotated[ClientInfo, Depends(get_client_info)]
