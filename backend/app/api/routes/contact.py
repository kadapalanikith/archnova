from fastapi import APIRouter, status

from app.api.deps import Client, DbSession
from app.models.contact import ContactMessage
from app.schemas.auth import normalise_email
from app.schemas.contact import ContactAccepted, ContactRequest

router = APIRouter(prefix="/contact", tags=["contact"])


@router.post("", response_model=ContactAccepted, status_code=status.HTTP_202_ACCEPTED)
def send_message(body: ContactRequest, db: DbSession, client: Client) -> ContactAccepted:
    """Store a message from the website's contact form.

    A filled-in honeypot field gets the same response but nothing is stored,
    so automated senders cannot tell they were filtered.
    """
    if not body.website:
        db.add(
            ContactMessage(
                name=body.name,
                email=normalise_email(str(body.email)),
                topic=body.topic,
                message=body.message,
                user_agent=(client.user_agent or "")[:255] or None,
            )
        )
        db.commit()
    return ContactAccepted()
