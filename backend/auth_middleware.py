"""
Supabase JWT validation middleware for FastAPI.

This module provides secure authentication verification for protected API endpoints.
It validates Supabase JWT tokens and extracts user identity from the authentication header.

CRITICAL SECURITY NOTES:
- Never trust user_id or email sent by the client in request body/params.
- Always derive identity from the validated JWT token.
- This middleware should be applied to all authenticated endpoints.
- Never expose service_role keys or internal tokens.
- The development fallback below is opt-in through ALLOW_DEV_FALLBACK, is
  refused outright when ENVIRONMENT is "production", and logs every use.
"""

import logging
import os
from typing import Optional

import jwt
from fastapi import HTTPException, Depends, Request
from pydantic import BaseModel

from backend.security_config import (
    DEVELOPMENT_FALLBACK_EMAIL,
    DEVELOPMENT_FALLBACK_USER_ID,
    dev_fallback_enabled,
)
from backend.token_verifier import TokenVerificationUnavailable, get_verifier

logger = logging.getLogger(__name__)


class SupabaseConfig:
    """Cached Supabase configuration."""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if not self._initialized:
            self.url = os.getenv("SUPABASE_URL")
            self.anon_key = os.getenv("SUPABASE_ANON_KEY")
            self.jwt_secret = os.getenv("SUPABASE_JWT_SECRET", "")
            self._initialized = True

    def is_configured(self) -> bool:
        return bool(self.url and self.anon_key)


class UserIdentity(BaseModel):
    """Validated user identity from JWT token."""

    user_id: str
    email: Optional[str] = None
    email_verified: bool = False

    class Config:
        frozen = True


def _describe_request(request: Optional[Request]) -> str:
    """Short request description for log lines. Never includes the token."""
    if request is None:
        return "unknown request"
    client = request.client.host if getattr(request, "client", None) else "unknown-client"
    return f"{client} {request.method} {request.url.path}"


def _development_fallback(request: Optional[Request], reason: str) -> UserIdentity:
    """Authenticate as the shared development user.

    Only reachable when ALLOW_DEV_FALLBACK is exactly "true" and ENVIRONMENT is
    not "production" (see backend.security_config.dev_fallback_enabled). Every
    use is logged as a warning, so a server that accidentally has the fallback
    switched on says so on every request it authenticates that way.
    """
    logger.warning(
        "SECURITY: development auth fallback ACTIVE for %s (reason: %s). "
        "Authenticated as %s without a valid token. Unset ALLOW_DEV_FALLBACK to stop this.",
        _describe_request(request),
        reason,
        DEVELOPMENT_FALLBACK_USER_ID,
    )
    return UserIdentity(
        user_id=DEVELOPMENT_FALLBACK_USER_ID,
        email=DEVELOPMENT_FALLBACK_EMAIL,
        email_verified=True,
    )


def _token_rejected(request: Optional[Request], error: Exception) -> UserIdentity:
    """Turn a token-validation failure into the dev fallback or a 401."""
    if dev_fallback_enabled():
        return _development_fallback(request, f"invalid token ({type(error).__name__})")

    if isinstance(error, jwt.ExpiredSignatureError):
        raise HTTPException(status_code=401, detail="Token has expired. Please log in again.")
    if isinstance(error, jwt.InvalidSignatureError):
        raise HTTPException(status_code=401, detail="Invalid token signature. Unauthorized.")
    if isinstance(error, jwt.DecodeError):
        raise HTTPException(status_code=401, detail="Could not decode authentication token.")

    # Never expose internal error details
    logger.warning("Token validation failed: %s", type(error).__name__)
    raise HTTPException(status_code=401, detail="Authentication failed. Please try again.")


async def get_supabase_user(request: Request) -> UserIdentity:
    """
    Extract and validate Supabase user from JWT token in Authorization header.

    Raises:
        HTTPException: 401 if token is invalid, expired, or missing.
        HTTPException: 403 if token is not properly signed.

    Returns:
        UserIdentity: Validated user information from the JWT.
    """
    auth_header = request.headers.get("Authorization", "")
    token = ""

    if auth_header.startswith("Bearer "):
        token = auth_header[7:]
    else:
        # Fallback to HTTP-only cookie
        token = request.cookies.get("nuvira_access_token", "")

    if not token:
        if dev_fallback_enabled():
            return _development_fallback(request, "no bearer token and no session cookie")
        raise HTTPException(status_code=401, detail="Missing or invalid authorization token")

    config = SupabaseConfig()

    # Supabase JWT tokens are signed with a secret key
    # For development/testing: can be found in Supabase dashboard → Project Settings → API
    # For production: must be obtained securely from environment
    # Verification uses the project's published keys when the project signs
    # asymmetrically, and the shared secret only when one is configured (legacy
    # projects). See backend/token_verifier.py.
    verifier = get_verifier(config.url or "", config.jwt_secret or "")
    if verifier is None:
        raise HTTPException(
            status_code=500,
            detail=(
                "Server authentication not configured. Set SUPABASE_URL so the "
                "project's published keys can be used, or SUPABASE_JWT_SECRET for "
                "a project that still signs tokens with the shared secret."
            ),
        )

    try:
        payload = verifier.verify(token)
    except TokenVerificationUnavailable as error:
        # The keys could not be fetched: a server problem, not a bad token.
        logger.warning("Could not fetch the project's signing keys: %s", error)
        raise HTTPException(
            status_code=503, detail="Authentication is temporarily unavailable"
        )
    except HTTPException:
        # An HTTPException raised while decoding must keep its own status code.
        raise
    except Exception as error:
        # Catching every decoding failure on purpose: a bad token is always a 401
        # (or the explicit dev fallback), never a 500 that leaks internals. The
        # HTTPException branch above stops this from swallowing a real one.
        return _token_rejected(request, error)

    user_id = payload.get("sub")
    email = payload.get("email")
    # Supabase does not issue a session for an unconfirmed address, so a token
    # that reached this point belongs to a usable account. The claim is absent on
    # this project's tokens, and reading absence as "unverified" locked every
    # signed-in user out of the product.
    email_verified_claim = payload.get("email_verified")
    email_verified = True if email_verified_claim is None else bool(email_verified_claim)

    if not user_id:
        if dev_fallback_enabled():
            return _development_fallback(request, "token without a user id")
        raise HTTPException(status_code=401, detail="Invalid token: missing user ID")

    return UserIdentity(
        user_id=user_id, email=email, email_verified=email_verified
    )


async def get_verified_user(user: UserIdentity = Depends(get_supabase_user)) -> UserIdentity:
    """
    Get a verified user (email must be confirmed).

    Use this for endpoints that require confirmed email.
    """
    if not user.email_verified:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "email_not_confirmed",
                "message": "Please verify your email address before asking a question.",
            },
        )

    return user

async def get_current_user(user: UserIdentity = Depends(get_supabase_user)) -> dict:
    """
    Backward-compatible wrapper for get_supabase_user that returns a dict.
    This is used by api.py to maintain compatibility with existing user['sub'] access.
    """
    return {
        "sub": user.user_id,
        "email": user.email,
        "email_verified": user.email_verified
    }
