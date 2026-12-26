"""
Supabase JWT validation middleware for FastAPI.

This module provides secure authentication verification for protected API endpoints.
It validates Supabase JWT tokens and extracts user identity from the authentication header.

CRITICAL SECURITY NOTES:
- Never trust user_id or email sent by the client in request body/params.
- Always derive identity from the validated JWT token.
- This middleware should be applied to all authenticated endpoints.
- Never expose service_role keys or internal tokens.
"""

import os
from functools import lru_cache
from typing import Optional
from datetime import datetime

import jwt
from fastapi import HTTPException, Depends, Request
from pydantic import BaseModel, ConfigDict


class SupabaseConfig:
    """Cached Supabase configuration."""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        # Always read current env values. This singleton may be instantiated
        # before dotenv is loaded; caching empty values would break auth for
        # the whole process lifetime.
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
    # None means the JWT does not carry a verification claim. Supabase already
    # enforces email confirmation at sign-in when it is enabled, so a missing
    # claim must not be treated as "unverified" (that would lock out every
    # account whose token omits the field).
    email_verified: Optional[bool] = None

    model_config = ConfigDict(frozen=True)


_jwks_clients: dict[str, jwt.PyJWKClient] = {}


def _get_jwks_client(supabase_url: str) -> jwt.PyJWKClient:
    """Return a cached PyJWKClient for Supabase's JWKS endpoint."""
    url = f"{supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"
    client = _jwks_clients.get(url)
    if client is None:
        client = jwt.PyJWKClient(url, cache_keys=True, timeout=5)
        _jwks_clients[url] = client
    return client


def decode_supabase_jwt(token: str) -> UserIdentity:
    """Validate a Supabase JWT (HS256 secret or ES256/RS256 JWKS) and return UserIdentity."""
    if not token:
        raise HTTPException(status_code=401, detail="Missing or invalid authorization token")

    config = SupabaseConfig()

    try:
        header = jwt.get_unverified_header(token)
        alg = header.get("alg")
        if alg not in {"HS256", "ES256", "RS256"}:
            raise HTTPException(status_code=401, detail="Unsupported authentication token algorithm.")

        if alg == "HS256":
            if not config.jwt_secret:
                raise HTTPException(
                    status_code=503,
                    detail="Server authentication is not configured (SUPABASE_JWT_SECRET is missing).",
                )
            key = config.jwt_secret
        else:
            if not config.url:
                raise HTTPException(
                    status_code=503,
                    detail="Server authentication is not configured (SUPABASE_URL is missing).",
                )
            signing_key = _get_jwks_client(config.url).get_signing_key_from_jwt(token)
            key = signing_key.key

        payload = jwt.decode(
            token,
            key,
            algorithms=[alg],
            options={"verify_exp": True, "verify_aud": False},
        )

        user_id = payload.get("sub")
        email = payload.get("email")
        user_meta = payload.get("user_metadata") if isinstance(payload.get("user_metadata"), dict) else {}
        raw_verified = payload.get("email_verified")
        if raw_verified is None:
            raw_verified = user_meta.get("email_verified")
        email_verified = raw_verified if isinstance(raw_verified, bool) else None

        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token: missing user ID")

        return UserIdentity(
            user_id=user_id, email=email, email_verified=email_verified
        )

    except HTTPException:
        raise
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired. Please log in again.")
    except jwt.InvalidSignatureError:
        raise HTTPException(status_code=401, detail="Invalid token signature. Unauthorized.")
    except jwt.DecodeError:
        raise HTTPException(status_code=401, detail="Could not decode authentication token.")
    except jwt.PyJWKClientConnectionError:
        # Supabase's JWKS endpoint was unreachable (network/TLS/proxy). This is
        # a server-side outage, not a bad user token, so it must not be a 401:
        # a 401 makes the client believe the session is over and logs the user out.
        raise HTTPException(
            status_code=503,
            detail="Authentication service is temporarily unreachable. Please try again.",
        )
    except jwt.PyJWKClientError:
        raise HTTPException(
            status_code=503,
            detail="Authentication keys are temporarily unavailable. Please try again.",
        )
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Authentication failed. Please try again.")
    except Exception:
        # Unexpected server error while validating auth: fail closed with 503,
        # never a 401 that would silently destroy the user's session.
        raise HTTPException(
            status_code=503,
            detail="Authentication could not be completed. Please try again.",
        )


async def get_supabase_user(request: Request) -> UserIdentity:
    """
    Extract and validate Supabase user from JWT token in Authorization header or cookie.

    If a Bearer token is present but invalid/expired, fall back to the HttpOnly
    cookie instead of rejecting the request: both carry the same user's tokens,
    and the cookie is refreshed in lock-step with the frontend session. This
    prevents a stale header from causing a spurious 401 (and a logout loop)
    while a perfectly valid cookie session exists.
    """
    auth_header = request.headers.get("Authorization", "")

    if auth_header.startswith("Bearer "):
        bearer_token = auth_header[7:]
        try:
            return decode_supabase_jwt(bearer_token)
        except HTTPException as error:
            # Only fall back for an authentication failure. Configuration or
            # upstream outages (503) must surface as-is.
            if error.status_code != 401:
                raise

    cookie_token = request.cookies.get("nuvira_access_token", "")
    if cookie_token:
        return decode_supabase_jwt(cookie_token)

    raise HTTPException(status_code=401, detail="Missing or invalid authorization token")


async def get_verified_user(user: UserIdentity = Depends(get_supabase_user)) -> UserIdentity:
    """
    Get a verified user (email must be confirmed).

    Use this for endpoints that require confirmed email.
    """
    if user.email_verified is False:
        raise HTTPException(status_code=403, detail="Email verification required. Please verify your email.")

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
