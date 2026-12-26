"""IDOR / BOLA ownership verification tests without global sys.modules mutation."""

import os
import sys
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from backend.api import app
from backend.auth_middleware import UserIdentity, get_verified_user


def test_idor_conversation_ownership_enforced():
    """Passing a conversation_id owned by another user must fail closed with 403."""
    app.dependency_overrides[get_verified_user] = lambda: UserIdentity(
        user_id="attacker-user",
        email="attacker@nuvira.local",
        email_verified=True,
    )
    client = TestClient(app)

    async def _deny_non_owner(conv_id: str, user: UserIdentity):
        raise HTTPException(status_code=403, detail="You do not have access to this resource")

    try:
        with patch.dict(os.environ, {"SUPABASE_SERVICE_ROLE_KEY": "test-service-key"}), \
             patch("backend.authorization.require_conversation_owner", side_effect=_deny_non_owner):
            res = client.post(
                "/api/chat",
                json={
                    "message": "What causes headache?",
                    "conversation_id": "550e8400-e29b-41d4-a716-446655440000",
                },
            )
            assert res.status_code == 403
            assert "access" in res.json()["detail"].lower()
    finally:
        app.dependency_overrides.clear()


def test_idor_delete_conversation_requires_authentication():
    app.dependency_overrides.clear()
    client = TestClient(app)
    res = client.delete("/api/conversations/550e8400-e29b-41d4-a716-446655440000")
    assert res.status_code == 401


def test_chat_greeting_succeeds_for_owner():
    app.dependency_overrides[get_verified_user] = lambda: UserIdentity(
        user_id="owner-user",
        email="owner@nuvira.local",
        email_verified=True,
    )
    client = TestClient(app)
    try:
        with patch("backend.authorization.require_conversation_owner", new=AsyncMock(return_value=True)):
            res = client.post("/api/chat", json={"message": "hello"})
            assert res.status_code == 200
            assert res.json()["response_type"] == "greeting"
    finally:
        app.dependency_overrides.clear()
