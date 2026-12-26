"""Token verification, both ways a Supabase project can sign a token."""

import json
import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from jwt.algorithms import ECAlgorithm

from backend.token_verifier import (
    DispatchingVerifier,
    JwksVerifier,
    SharedSecretVerifier,
    TokenVerificationError,
    TokenVerificationUnavailable,
    build_verifier,
)

JWKS_URL = "https://example.supabase.co/auth/v1/.well-known/jwks.json"


def _keypair():
    private = ec.generate_private_key(ec.SECP256R1())
    jwk = json.loads(ECAlgorithm.to_jwk(private.public_key()))
    jwk.update({"kid": "test-key", "alg": "ES256", "use": "sig"})
    return private, jwk


class StubJwksClient:
    """Stands in for PyJWKClient: returns the one key the test published."""

    def __init__(self, jwk):
        self._jwk = jwk

    def get_signing_key_from_jwt(self, token):
        return jwt.PyJWK(self._jwk, algorithm="ES256")


class BrokenJwksClient:
    def get_signing_key_from_jwt(self, token):
        raise OSError("network down")


def _token(private, **claims):
    payload = {"sub": "user-1", "exp": time.time() + 60}
    payload.update(claims)
    return jwt.encode(payload, private, algorithm="ES256", headers={"kid": "test-key"})


def test_asymmetric_token_is_accepted():
    private, jwk = _keypair()
    verifier = JwksVerifier(JWKS_URL, client=StubJwksClient(jwk))
    assert verifier.verify(_token(private))["sub"] == "user-1"


def test_token_signed_by_another_key_is_rejected():
    _, jwk = _keypair()
    stranger = ec.generate_private_key(ec.SECP256R1())
    verifier = JwksVerifier(JWKS_URL, client=StubJwksClient(jwk))
    with pytest.raises(TokenVerificationError):
        verifier.verify(_token(stranger))


def test_symmetric_algorithm_is_rejected_by_the_jwks_verifier():
    """A project that signs asymmetrically must never accept an HS256 token:
    that is the classic algorithm-confusion attack."""
    _, jwk = _keypair()
    verifier = JwksVerifier(JWKS_URL, client=StubJwksClient(jwk))
    hs_token = jwt.encode({"sub": "user-1"}, "shared-secret", algorithm="HS256")
    with pytest.raises(TokenVerificationError):
        verifier.verify(hs_token)


def test_alg_none_is_rejected():
    _, jwk = _keypair()
    verifier = JwksVerifier(JWKS_URL, client=StubJwksClient(jwk))
    forged = "eyJhbGciOiJub25lIn0.eyJzdWIiOiIxMjM0NTY3ODkwIn0."
    with pytest.raises(TokenVerificationError):
        verifier.verify(forged)


def test_expired_token_is_rejected():
    private, jwk = _keypair()
    verifier = JwksVerifier(JWKS_URL, client=StubJwksClient(jwk))
    with pytest.raises(TokenVerificationError):
        verifier.verify(_token(private, exp=1))


def test_unreachable_jwks_is_reported_as_unavailable():
    verifier = JwksVerifier(JWKS_URL, client=BrokenJwksClient())
    with pytest.raises(TokenVerificationUnavailable):
        verifier.verify(_token(ec.generate_private_key(ec.SECP256R1())))


def test_shared_secret_verifier_round_trip():
    token = jwt.encode({"sub": "user-1", "exp": time.time() + 60}, "secret", algorithm="HS256")
    assert SharedSecretVerifier("secret").verify(token)["sub"] == "user-1"


def test_a_deployment_with_both_uses_each_strategy_for_its_own_tokens():
    """A stale shared secret in the environment must not reject asymmetric tokens."""
    verifier = build_verifier("https://p.supabase.co", "secret")
    assert isinstance(verifier, DispatchingVerifier)


def test_without_a_secret_the_published_keys_are_used():
    verifier = build_verifier("https://p.supabase.co", "")
    assert isinstance(verifier, DispatchingVerifier)


def test_with_neither_nothing_is_configured():
    assert build_verifier("", "") is None
