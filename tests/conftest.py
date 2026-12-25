"""Shared fixtures."""

import os

import pytest
from fastapi.testclient import TestClient

from backend import rate_limit
from backend.api import app
from backend.auth_middleware import UserIdentity, get_verified_user
from backend.services.chat_service import ChatAnswer, ChatSource


def pytest_collection_modifyitems(config, items):
    """Integration tests (models, a running server) only run on request."""
    if os.getenv("RUN_INTEGRATION") == "1":
        return
    skip = pytest.mark.skip(reason="integration test: set RUN_INTEGRATION=1 to run")
    for item in items:
        if "integration" in item.keywords:
            item.add_marker(skip)


@pytest.fixture(autouse=True)
def reset_rate_limits():
    """The limiter keeps counters in module state, so clear them per test."""
    rate_limit._request_history.clear()
    rate_limit._daily_counts.clear()
    rate_limit._last_reset = __import__("time").time()
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def user():
    return UserIdentity(user_id="test-user", email="test@example.com", email_verified=True)


@pytest.fixture
def client(user):
    app.dependency_overrides[get_verified_user] = lambda: user
    return TestClient(app)


class FakeChatService:
    """Stands in for the real pipeline so tests never touch a model."""

    def __init__(self):
        self.calls = []

    async def answer(self, **kwargs):
        self.calls.append(kwargs)
        return ChatAnswer(
            answer="Test answer",
            sources=[ChatSource(section_name="Section", section_number="1", text="text")],
            conversation_id=kwargs.get("conversation_id"),
        )


@pytest.fixture
def fake_chat():
    return FakeChatService()


class FakeFeedbackService:
    """Stands in for the feedback store; records what it was asked to save."""

    def __init__(self):
        self.votes = []

    async def record(self, user_id, message_id, feedback):
        self.votes.append((user_id, message_id, feedback))


@pytest.fixture
def feedback_client(user):
    from backend.providers import get_feedback_service

    service = FakeFeedbackService()
    app.dependency_overrides[get_verified_user] = lambda: user
    app.dependency_overrides[get_feedback_service] = lambda: service
    return TestClient(app)


@pytest.fixture
def chat_client(user, fake_chat):
    from backend.providers import get_chat_service

    app.dependency_overrides[get_verified_user] = lambda: user
    app.dependency_overrides[get_chat_service] = lambda: fake_chat
    return TestClient(app)
