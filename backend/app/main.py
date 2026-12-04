"""FastAPI application factory."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session, sessionmaker

from app.api.router import api_router
from app.core.config import Settings, get_settings
from app.core.database import create_db_engine, make_session_factory
from app.core.errors import install_error_handlers
from app.core.limits import BodySizeLimitMiddleware
from app.core.logging import configure_logging
from app.integrations.email import DevelopmentLogSender, DisabledSender, EmailSender


def create_app(
    settings: Settings | None = None,
    *,
    session_factory: sessionmaker[Session] | None = None,
    email_sender: EmailSender | None = None,
) -> FastAPI:
    """Build the app. Tests inject ``session_factory`` and ``email_sender``."""
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="ArchNova API",
        version="0.2.0",
        # Interactive docs are disabled in production.
        docs_url=None if settings.env == "production" else "/docs",
        redoc_url=None,
        openapi_url=None if settings.env == "production" else "/openapi.json",
    )
    if session_factory is None and settings.database_url:
        session_factory = make_session_factory(create_db_engine(settings.database_url))
    if email_sender is None:
        email_sender = DevelopmentLogSender() if settings.env == "development" else DisabledSender()
    app.state.settings = settings
    app.state.session_factory = session_factory
    app.state.email_sender = email_sender

    install_error_handlers(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=settings.max_request_bytes)
    app.include_router(api_router, prefix=settings.api_prefix)
    return app


app = create_app()
