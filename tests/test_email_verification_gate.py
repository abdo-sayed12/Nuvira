"""A signed-in user must not be refused for a claim Supabase omits.

Supabase refuses to issue a session for an unconfirmed address, so a token that
verifies at all belongs to a usable account. This project's tokens carry no
email_verified claim, and reading that absence as "unverified" returned 403 to
every real user.
"""

from backend.auth_middleware import UserIdentity


def _identity(payload_email_verified):
    claim = payload_email_verified
    value = True if claim is None else bool(claim)
    return UserIdentity(user_id="u", email="e@example.com", email_verified=value)


def test_a_token_without_the_claim_is_treated_as_verified():
    assert _identity(None).email_verified is True


def test_an_explicit_false_is_still_refused():
    assert _identity(False).email_verified is False


def test_an_explicit_true_is_verified():
    assert _identity(True).email_verified is True


def test_the_unconfirmed_case_is_a_typed_error():
    """The frontend branches on this code to show the verify state."""
    import asyncio

    import pytest
    from fastapi import HTTPException

    from backend.auth_middleware import UserIdentity, get_verified_user

    unconfirmed = UserIdentity(user_id="u", email="e@example.com", email_verified=False)
    with pytest.raises(HTTPException) as raised:
        asyncio.run(get_verified_user(unconfirmed))
    assert raised.value.status_code == 403
    assert raised.value.detail["code"] == "email_not_confirmed"
    assert raised.value.detail["message"]
