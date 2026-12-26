"""Verification of user tokens.

A Supabase project can sign a user's token in two ways, and this module handles
both so a deployment does not have to know which one it has:

* **Asymmetric (current).** RS256, ES256 and friends. The private key never
  leaves Supabase, and the public keys are published at
  ``<project>/auth/v1/.well-known/jwks.json``. Verification needs no shared
  secret at all.
* **Symmetric (legacy).** HS256 signed with the project's JWT secret, which the
  server has to hold.

If SUPABASE_JWT_SECRET is set it is used, because a project that still signs
symmetrically cannot be verified any other way. Otherwise the JWKS endpoint is
used, so a modern project needs no shared secret.
"""

from __future__ import annotations

from typing import Any, Optional

import jwt

ASYMMETRIC_ALGORITHMS = {
    "RS256",
    "RS384",
    "RS512",
    "ES256",
    "ES384",
    "ES512",
    "EdDSA",
}


# Supabase issues user tokens with "aud": "authenticated". PyJWT rejects any
# token that carries an audience claim when no audience is passed, which made
# every real sign-in a 401. The audience is not what this service authorises on:
# the subject is, and it is checked after decoding.
_DECODE_OPTIONS = {"verify_exp": True, "verify_aud": False}


class TokenVerificationError(Exception):
    """The token is not valid."""


class TokenVerificationUnavailable(Exception):
    """The keys could not be fetched, so the token could not be checked."""


class SharedSecretVerifier:
    """Legacy HS256 verification with the project's JWT secret."""

    def __init__(self, secret: str) -> None:
        self._secret = secret

    def verify(self, token: str) -> dict[str, Any]:
        return jwt.decode(
            token,
            self._secret,
            algorithms=["HS256"],
            options=_DECODE_OPTIONS,
        )


class JwksVerifier:
    """Asymmetric verification against the project's published keys."""

    def __init__(self, jwks_url: str, client: Any = None) -> None:
        self._jwks_url = jwks_url
        self._client = client

    def _jwks_client(self):
        if self._client is None:
            self._client = jwt.PyJWKClient(self._jwks_url, cache_keys=True, lifespan=3600)
        return self._client

    def verify(self, token: str) -> dict[str, Any]:
        try:
            header = jwt.get_unverified_header(token)
        except jwt.DecodeError as error:
            raise TokenVerificationError(str(error)) from error

        algorithm = str(header.get("alg", ""))
        if algorithm not in ASYMMETRIC_ALGORITHMS:
            raise TokenVerificationError(f"unexpected token algorithm {algorithm!r}")

        try:
            signing_key = self._jwks_client().get_signing_key_from_jwt(token)
        except Exception as error:
            # PyJWT signals an unreachable JWKS endpoint with its own exception
            # class, whose name and location differ between releases, so match on
            # the behaviour (a connection failure) rather than the class.
            if type(error).__name__ == "PyJWKClientConnectionError" or isinstance(
                error, OSError
            ):
                raise TokenVerificationUnavailable(str(error)) from error
            # Unknown key id, malformed JWKS, no matching key: the token is bad.
            raise TokenVerificationError(str(error)) from error

        try:
            claims = jwt.decode(
                token,
                signing_key.key,
                algorithms=[algorithm],
                options=_DECODE_OPTIONS,
            )
            if not claims.get("sub"):
                raise TokenVerificationError("token has no subject")
            return claims
        except jwt.InvalidTokenError as error:
            raise TokenVerificationError(str(error)) from error


class DispatchingVerifier:
    """Verify each token with the strategy its own algorithm calls for.

    A project can hold both an old shared secret and published asymmetric keys,
    and a deployment that still has the secret in its environment must not
    reject the tokens the project now issues. Choosing by the token's algorithm
    is the only choice that is right for both.
    """

    def __init__(self, supabase_url: str, jwt_secret: str) -> None:
        self._jwks = (
            JwksVerifier(f"{supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json")
            if supabase_url
            else None
        )
        self._shared = SharedSecretVerifier(jwt_secret) if jwt_secret else None

    def verify(self, token: str) -> dict[str, Any]:
        try:
            algorithm = str(jwt.get_unverified_header(token).get("alg", ""))
        except jwt.DecodeError as error:
            raise TokenVerificationError(str(error)) from error

        if algorithm == "HS256":
            if self._shared is None:
                raise TokenVerificationError("no shared secret configured")
            return self._shared.verify(token)
        if self._jwks is None:
            raise TokenVerificationError("no published keys configured")
        return self._jwks.verify(token)


def build_verifier(supabase_url: str, jwt_secret: str):
    """Pick the verification strategy for this deployment, or None if neither is set."""
    if not supabase_url and not jwt_secret:
        return None
    return DispatchingVerifier(supabase_url, jwt_secret)


_cache: dict[tuple[str, str], Any] = {}


def get_verifier(supabase_url: str, jwt_secret: str):
    """Cached build_verifier, so the JWKS client and its key cache are reused."""
    key = (supabase_url or "", jwt_secret or "")
    if key not in _cache:
        _cache[key] = build_verifier(*key)
    return _cache[key]
