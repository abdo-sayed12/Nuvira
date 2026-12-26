"""Supabase access.

Every direct HTTP call to Supabase lives here so routers and services never
build URLs, keys or headers themselves. The client uses the service role key,
which bypasses Row Level Security, so this module is server-side only.
"""

from __future__ import annotations

from typing import Any, Optional

import httpx

from backend import config

TIMEOUT_SECONDS = 5.0


class SupabaseUnavailable(RuntimeError):
    """Could not reach Supabase (transport error)."""


class SupabaseError(RuntimeError):
    """Supabase answered with an unexpected status code."""


def is_configured() -> bool:
    """True when the URL and the service role key are both present."""
    return bool(config.SUPABASE_URL and config.SUPABASE_SERVICE_ROLE_KEY)


def _headers(prefer: Optional[str] = None) -> dict[str, str]:
    key = config.SUPABASE_SERVICE_ROLE_KEY
    headers = {"apikey": key, "Authorization": f"Bearer {key}"}
    if prefer:
        headers["Prefer"] = prefer
    return headers


async def _request(
    method: str,
    path: str,
    *,
    prefer: Optional[str] = None,
    params: Optional[dict[str, str]] = None,
    json: Optional[dict[str, Any]] = None,
) -> httpx.Response:
    if not config.SUPABASE_URL:
        raise SupabaseError("SUPABASE_URL is not configured")
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
            return await client.request(
                method,
                f"{config.SUPABASE_URL}{path}",
                headers=_headers(prefer),
                params=params,
                json=json,
            )
    except httpx.HTTPError as error:
        raise SupabaseUnavailable(str(error)) from error


# ---------------------------------------------------------------------------
# conversations / messages
# ---------------------------------------------------------------------------
async def create_conversation(user_id: str, title: str) -> Optional[str]:
    """Create a conversation row and return its id, or None if it was not created."""
    response = await _request(
        "POST",
        "/rest/v1/conversations",
        prefer="return=representation",
        json={"user_id": user_id, "title": title},
    )
    if response.status_code not in (200, 201):
        return None
    try:
        return response.json()[0]["id"]
    except (ValueError, KeyError, IndexError, TypeError):
        return None


async def insert_message(conversation_id: str, user_id: str, role: str, content: str) -> None:
    """Append one turn to a conversation."""
    await _request(
        "POST",
        "/rest/v1/messages",
        json={
            "conversation_id": str(conversation_id),
            "user_id": user_id,
            "role": role,
            "content": content,
        },
    )


async def get_conversation_owner(conversation_id: str) -> Optional[str]:
    """Return the owner id of a conversation, or None when it does not exist."""
    response = await _request(
        "GET",
        "/rest/v1/conversations",
        params={"id": f"eq.{conversation_id}", "select": "user_id"},
    )
    if response.status_code != 200:
        raise SupabaseError("Database authorization error")
    data = response.json()
    if not data:
        return None
    return data[0].get("user_id")


async def list_conversations(user_id: str, limit: int = 50) -> list[dict[str, Any]]:
    """A user's conversations, newest first."""
    response = await _request(
        "GET",
        "/rest/v1/conversations",
        params={
            "user_id": f"eq.{user_id}",
            "select": "id,title,created_at",
            "order": "created_at.desc",
            "limit": str(limit),
        },
    )
    if response.status_code != 200:
        raise SupabaseError("Could not read conversations")
    try:
        return response.json()
    except ValueError:
        raise SupabaseError("Could not read conversations")


async def list_messages(
    conversation_id: str, user_id: str, limit: int = 500
) -> list[dict[str, Any]]:
    """Every turn in one conversation, oldest first.

    The user_id filter is the authorization: a conversation that belongs to
    someone else returns nothing.
    """
    response = await _request(
        "GET",
        "/rest/v1/messages",
        params={
            "conversation_id": f"eq.{conversation_id}",
            "user_id": f"eq.{user_id}",
            "select": "id,role,content,created_at",
            "order": "created_at.asc",
            "limit": str(limit),
        },
    )
    if response.status_code != 200:
        raise SupabaseError("Could not read messages")
    try:
        return response.json()
    except ValueError:
        raise SupabaseError("Could not read messages")


async def delete_conversation(conversation_id: str, user_id: str) -> bool:
    """Delete one of the user's conversations. Messages cascade."""
    response = await _request(
        "DELETE",
        "/rest/v1/conversations",
        params={"id": f"eq.{conversation_id}", "user_id": f"eq.{user_id}"},
    )
    return response.status_code in (200, 204)


# ---------------------------------------------------------------------------
# feedback
# ---------------------------------------------------------------------------
async def upsert_feedback(user_id: str, message_id: str, feedback: str) -> None:
    """Record a thumbs up/down, replacing the user's previous vote on that message."""
    await _request(
        "POST",
        "/rest/v1/feedback",
        prefer="resolution=merge-duplicates",
        json={"user_id": user_id, "message_id": str(message_id), "feedback": feedback},
    )


# ---------------------------------------------------------------------------
# auth
# ---------------------------------------------------------------------------
async def refresh_access_token(refresh_token: str) -> Optional[dict[str, Any]]:
    """Exchange a refresh token for a new session, or None when Supabase refuses."""
    if not config.SUPABASE_URL or not config.SUPABASE_ANON_KEY:
        return None
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
            response = await client.post(
                f"{config.SUPABASE_URL}/auth/v1/token?grant_type=refresh_token",
                headers={"apikey": config.SUPABASE_ANON_KEY},
                json={"refresh_token": refresh_token},
            )
    except httpx.HTTPError as error:
        raise SupabaseUnavailable(str(error)) from error
    if response.status_code >= 400:
        return None
    try:
        return response.json()
    except ValueError:
        return None
