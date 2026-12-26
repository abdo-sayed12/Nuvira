"""Supabase user tokens carry an audience claim, and must still verify.

PyJWT rejects any token with an "aud" claim when no audience is passed, which
made every real sign-in a 401 against the deployed API.
"""

import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec

from backend.token_verifier import (
    JwksVerifier,
    TokenVerificationError,
    build_verifier,
)

KEY = ec.generate_private_key(ec.SECP256R1())


class _SigningKey:
    def __init__(self, key):
        self.key = key


class _Client:
    def __init__(self, key):
        self._key = key

    def get_signing_key_from_jwt(self, token):
        return _SigningKey(self._key)


def _token(claims, key=KEY, algorithm="ES256", headers=None):
    payload = {"exp": int(time.time()) + 600, **claims}
    return jwt.encode(payload, key, algorithm=algorithm, headers=headers or {"kid": "test"})


def test_a_supabase_token_with_an_audience_verifies():
    verifier = JwksVerifier("https://example.invalid/jwks.json", client=_Client(KEY.public_key()))
    claims = verifier.verify(_token({"sub": "user-1", "aud": "authenticated", "role": "authenticated"}))
    assert claims["sub"] == "user-1"


def test_a_token_without_a_subject_is_refused():
    verifier = JwksVerifier("https://example.invalid/jwks.json", client=_Client(KEY.public_key()))
    with pytest.raises(TokenVerificationError):
        verifier.verify(_token({"aud": "authenticated"}))


def test_a_symmetric_token_is_refused_by_the_key_verifier():
    verifier = JwksVerifier("https://example.invalid/jwks.json", client=_Client(KEY.public_key()))
    with pytest.raises(TokenVerificationError):
        verifier.verify(jwt.encode({"sub": "x", "exp": int(time.time()) + 600}, "secret", algorithm="HS256"))


def test_a_wrong_signature_is_refused():
    other = ec.generate_private_key(ec.SECP256R1())
    verifier = JwksVerifier("https://example.invalid/jwks.json", client=_Client(KEY.public_key()))
    with pytest.raises(TokenVerificationError):
        verifier.verify(_token({"sub": "user-1"}, key=other))


def test_no_configuration_means_no_verifier():
    assert build_verifier("", "") is None
