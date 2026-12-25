"""IDOR protection: a supplied conversation_id must belong to the caller.

The ownership store is replaced through a dependency override, so these tests
exercise the real authorization path without a database.
"""

import pytest
from fastapi.testclient import TestClient

from backend.api import app
from backend.auth_middleware import get_verified_user
from backend.providers import get_chat_service, get_ownership_checker
from backend.services.chat_service import ChatAnswer

CONVERSATION_ID = "550e8400-e29b-41d4-a716-446655440000"


class FakeChatService:
    def __init__(self):
        self.calls = []

    async def answer(self, **kwargs):
        self.calls.append(kwargs)
        return ChatAnswer(answer="ok", sources=[], conversation_id=kwargs.get("conversation_id"))


class FakeOwnershipChecker:
    def __init__(self, owner_id, configured=True):
        self.owner_id = owner_id
        self.configured = configured
        self.checked = []

    def is_configured(self):
        return self.configured

    async def get_owner(self, conversation_id):
        self.checked.append(conversation_id)
        return self.owner_id


@pytest.fixture
def make_client(user):
    def _make(owner_id, configured=True):
        service = FakeChatService()
        checker = FakeOwnershipChecker(owner_id, configured)
        app.dependency_overrides[get_verified_user] = lambda: user
        app.dependency_overrides[get_chat_service] = lambda: service
        app.dependency_overrides[get_ownership_checker] = lambda: checker
        return TestClient(app), service, checker

    return _make


def test_own_conversation_is_allowed(make_client):
    client, service, checker = make_client("test-user")
    response = client.post(
        "/api/chat", json={"message": "hello", "conversation_id": CONVERSATION_ID}
    )
    assert response.status_code == 200
    assert checker.checked == [CONVERSATION_ID]
    assert service.calls[0]["conversation_id"] == CONVERSATION_ID


def test_foreign_conversation_is_forbidden(make_client):
    client, service, _ = make_client("someone-else")
    response = client.post(
        "/api/chat", json={"message": "hello", "conversation_id": CONVERSATION_ID}
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "You do not have access to this resource"
    assert service.calls == []


def test_missing_conversation_is_not_found(make_client):
    client, service, _ = make_client(None)
    response = client.post(
        "/api/chat", json={"message": "hello", "conversation_id": CONVERSATION_ID}
    )
    assert response.status_code == 404
    assert service.calls == []


def test_unconfigured_store_fails_closed(make_client):
    client, service, _ = make_client("test-user", configured=False)
    response = client.post(
        "/api/chat", json={"message": "hello", "conversation_id": CONVERSATION_ID}
    )
    assert response.status_code == 500
    assert service.calls == []


def test_no_conversation_id_skips_the_check(make_client):
    client, service, checker = make_client("someone-else")
    response = client.post("/api/chat", json={"message": "hello"})
    assert response.status_code == 200
    assert checker.checked == []
