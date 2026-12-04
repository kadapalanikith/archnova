"""Outgoing email. Phase 2 ships only non-delivering senders.

A real provider (SMTP or an API) is added before launch; until then, reset
links are logged in development and dropped (with a warning) elsewhere.
"""

import logging
from dataclasses import dataclass, field
from typing import Protocol

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class EmailMessage:
    to: str
    subject: str
    body: str


class EmailSender(Protocol):
    def send(self, message: EmailMessage) -> None: ...


class DevelopmentLogSender:
    """Development only: writes the message, including links, to the log."""

    def send(self, message: EmailMessage) -> None:
        logger.info("DEV EMAIL to=%s subject=%s\n%s", message.to, message.subject, message.body)


class DisabledSender:
    """Staging/production until a provider exists: never logs message bodies."""

    def send(self, message: EmailMessage) -> None:
        logger.warning("Email delivery is not configured; dropped %r", message.subject)


@dataclass
class CapturingSender:
    """Tests: keeps sent messages in memory."""

    outbox: list[EmailMessage] = field(default_factory=list[EmailMessage])

    def send(self, message: EmailMessage) -> None:
        self.outbox.append(message)
