"""Recording thumbs up/down on an assistant message."""

from __future__ import annotations

from typing import Optional, Protocol


class FeedbackRepository(Protocol):
    async def upsert_feedback(self, user_id: str, message_id: str, feedback: str) -> None: ...


class FeedbackUnavailable(RuntimeError):
    """The vote could not be stored."""


class FeedbackService:
    def __init__(self, repository: Optional[FeedbackRepository] = None) -> None:
        self._repository = repository

    async def record(self, user_id: str, message_id: str, feedback: str) -> None:
        """Store the vote.

        A missing repository means "not configured": nothing is written and the
        caller still reports success, which is how the endpoint behaved when
        Supabase was unconfigured.
        """
        if self._repository is None:
            return
        try:
            await self._repository.upsert_feedback(user_id, message_id, feedback)
        except Exception as error:
            raise FeedbackUnavailable(str(error)) from error
