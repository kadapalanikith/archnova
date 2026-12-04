"""POST /contact stores website messages; the honeypot silently drops bots."""

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import ContactMessage, ContactTopic

VALID = {
    "name": "Asha",
    "email": "Asha@Example.com",
    "topic": "early_access",
    "message": "I am planning a house on a 30 x 40 plot.",
}


def count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(ContactMessage)) or 0


def test_message_is_stored(client: TestClient, db: Session) -> None:
    response = client.post("/api/v1/contact", json=VALID, headers={"User-Agent": "pytest-agent"})
    assert response.status_code == 202
    assert response.json() == {"received": True}
    stored = db.scalars(select(ContactMessage)).one()
    assert stored.email == "asha@example.com"
    assert stored.topic is ContactTopic.EARLY_ACCESS
    assert stored.user_agent == "pytest-agent"


def test_topic_defaults_to_general(client: TestClient, db: Session) -> None:
    body = {k: v for k, v in VALID.items() if k != "topic"}
    assert client.post("/api/v1/contact", json=body).status_code == 202
    assert db.scalars(select(ContactMessage)).one().topic is ContactTopic.GENERAL


def test_honeypot_is_accepted_but_not_stored(client: TestClient, db: Session) -> None:
    response = client.post("/api/v1/contact", json={**VALID, "website": "http://spam.example"})
    assert response.status_code == 202
    assert count(db) == 0


def test_invalid_messages_are_rejected(client: TestClient, db: Session) -> None:
    for patch in (
        {"email": "not-an-email"},
        {"message": "short"},
        {"message": "x" * 5001},
        {"name": "   "},
        {"topic": "sales"},
        {"unexpected": True},
    ):
        response = client.post("/api/v1/contact", json={**VALID, **patch})
        assert response.status_code == 422, patch
        assert response.json()["error"]["code"] == "validation_error"
    assert count(db) == 0
