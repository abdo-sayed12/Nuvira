"""Session logic.

Both vendor-specific pieces arrive as callables, so this module can be reused
with a different identity provider:

    decode_token(token) -> payload     raises when the token is not valid
    refresh_tokens(refresh_token)      returns a token payload or None
"""

from __future__ import annotations

from typing import Any, Awaitable, Callable, Optional

TokenDecoder = Callable[[str], Any]
TokenRefresher = Callable[[str], Awaitable[Optional[dict]]]


class AuthService:
    def __init__(
        self,
        decode_token: TokenDecoder,
        refresh_tokens: Optional[TokenRefresher] = None,
    ) -> None:
        self._decode_token = decode_token
        self._refresh_tokens = refresh_tokens

    def is_valid_token(self, token: str) -> bool:
        try:
            self._decode_token(token)
            return True
        except Exception:
            return False

    def can_refresh(self) -> bool:
        return self._refresh_tokens is not None

    async def refresh(self, refresh_token: str) -> Optional[dict]:
        if self._refresh_tokens is None:
            return None
        return await self._refresh_tokens(refresh_token)
