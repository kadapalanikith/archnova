from typing import Annotated

from pydantic import AfterValidator, EmailStr, Field

from app.models.contact import ContactTopic
from app.schemas.common import APIModel


def _not_blank(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("must not be blank")
    return value


class ContactRequest(APIModel):
    name: Annotated[str, Field(min_length=1, max_length=80), AfterValidator(_not_blank)]
    email: EmailStr
    topic: ContactTopic = ContactTopic.GENERAL
    message: Annotated[str, Field(min_length=10, max_length=5000), AfterValidator(_not_blank)]
    # Honeypot: hidden from people by the website; bots that fill it are ignored.
    website: str = Field(default="", max_length=200)


class ContactAccepted(APIModel):
    received: bool = True
