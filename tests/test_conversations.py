"""The history endpoints the browser reads instead of localStorage."""

import pytest

from backend.repositories import supabase


@pytest.fixture
def history(monkeypatch):
    """In-memory stand-in for the two Supabase reads."""

    stored = {
        "c1": {
            "user_id": "test-user",
            "title": "High blood pressure",
            "created_at": "2026-12-26T08:00:00+00:00",
            "messages": [
                {"id": "m1", "role": "user", "content": "what causes high blood pressure"},
                {"id": "m2", "role": "assistant", "content": "Several things contribute."},
            ],
        }
    }

    async def list_conversations(user_id, limit=50):
        return [
            {"id": key, "title": row["title"], "created_at": row["created_at"]}
            for key, row in stored.items()
            if row["user_id"] == user_id
        ]

    async def list_messages(conversation_id, user_id, limit=500):
        row = stored.get(conversation_id)
        if row is None or row["user_id"] != user_id:
            return []
        return [
            {
                "id": message["id"],
                "role": message["role"],
                "content": message["content"],
                "created_at": row["created_at"],
            }
            for message in row["messages"]
        ]

    async def delete_conversation(conversation_id, user_id):
        row = stored.get(conversation_id)
        if row is None or row["user_id"] != user_id:
            return False
        del stored[conversation_id]
        return True

    monkeypatch.setattr(supabase, "list_conversations", list_conversations)
    monkeypatch.setattr(supabase, "list_messages", list_messages)
    monkeypatch.setattr(supabase, "delete_conversation", delete_conversation)
    return stored


def test_history_lists_only_the_signed_in_users_conversations(client, history):
    response = client.get("/api/conversations")
    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == ["c1"]
    assert response.json()[0]["title"] == "High blood pressure"


def test_history_returns_the_turns_in_order(client, history):
    response = client.get("/api/conversations/c1")
    assert response.status_code == 200
    body = response.json()
    assert [message["role"] for message in body["messages"]] == ["user", "assistant"]
    assert body["messages"][0]["content"] == "what causes high blood pressure"


def test_history_hides_someone_elses_conversation(client, history):
    history["c1"]["user_id"] = "another-user"
    assert client.get("/api/conversations/c1").status_code == 404
    assert client.get("/api/conversations").json() == []


def test_deleting_a_conversation_removes_it(client, history):
    assert client.delete("/api/conversations/c1").status_code == 200
    assert client.get("/api/conversations/c1").status_code == 404


def test_deleting_someone_elses_conversation_is_a_404(client, history):
    history["c1"]["user_id"] = "another-user"
    assert client.delete("/api/conversations/c1").status_code == 404


def test_history_reports_unavailable_instead_of_crashing(client, monkeypatch):
    async def boom(*args, **kwargs):
        raise supabase.SupabaseError("down")

    monkeypatch.setattr(supabase, "list_conversations", boom)
    response = client.get("/api/conversations")
    assert response.status_code == 503
