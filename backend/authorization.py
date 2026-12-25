"""Authorization and access control.

This module implements IDOR/BOLA (Broken Object Level Authorization) prevention:
an authenticated user may only reach their own conversations. It talks to a
checker it is given, so it has no dependency on how ownership is stored.

The messages and status codes are the ones the endpoint has always returned:
500 when ownership cannot be checked at all, 503 when the store is unreachable,
404 when the resource does not exist, 403 when it belongs to someone else.
"""

from __future__ import annotations

from typing import Optional, Protocol

from fastapi import HTTPException

from backend.auth_middleware import UserIdentity


class OwnershipChecker(Protocol):
    def is_configured(self) -> bool: ...

    async def get_owner(self, conversation_id: str) -> Optional[str]: ...


class OwnershipStoreUnavailable(RuntimeError):
    """The store could not be reached."""


class OwnershipStoreError(RuntimeError):
    """The store answered with an unexpected status."""


async def require_conversation_owner(
    conversation_id: str,
    user: UserIdentity,
    checker: OwnershipChecker,
) -> UserIdentity:
    """Return the user when they own the conversation, otherwise raise."""
    if not checker.is_configured():
        raise HTTPException(
            status_code=500,
            detail="Database credentials missing. Cannot verify authorization.",
        )

    try:
        owner_id = await checker.get_owner(conversation_id)
    except OwnershipStoreUnavailable:
        raise HTTPException(status_code=503, detail="Service temporarily unavailable")
    except OwnershipStoreError:
        raise HTTPException(status_code=500, detail="Database authorization error")
    except Exception:
        raise HTTPException(status_code=500, detail="Database authorization error")

    if owner_id is None:
        raise HTTPException(status_code=404, detail="Resource not found")
    if str(owner_id) != str(user.user_id):
        raise HTTPException(
            status_code=403, detail="You do not have access to this resource"
        )
    return user


async def require_admin(user: UserIdentity) -> UserIdentity:
    """Placeholder: no admin path exists yet, so every call is refused."""
    raise HTTPException(
        status_code=403, detail="This operation requires admin privileges"
    )


def verify_user_owns_message(user_id: str, message_user_id: str) -> bool:
    return user_id == message_user_id


def verify_user_owns_feedback(user_id: str, feedback_user_id: str) -> bool:
    return user_id == feedback_user_id


UNAUTHORIZED_MESSAGE = "You do not have access to this resource"
NOT_FOUND_MESSAGE = "Resource not found"
