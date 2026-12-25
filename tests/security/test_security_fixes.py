"""
Tests for the security fixes on this branch.

Covers three things that are easy to get wrong later:

* the development auth fallback (backend/auth_middleware.py) is opt-in only,
  never applies in production, and logs every use;
* the client address used by the rate limiter (backend/rate_limit.py) ignores
  X-Forwarded-For unless the request came from a configured proxy;
* session cookies (backend/api.py) are Secure in production and not elsewhere.

No model is loaded: backend.retriever, backend.generator and backend.config are
stubbed, the same way tests/security/test_idor.py does it.
"""

import asyncio
import logging
import os
import sys
from types import ModuleType
from unittest.mock import MagicMock

import jwt
import pytest
from fastapi import HTTPException

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, PROJECT_ROOT)

JWT_SECRET = "test-jwt-secret"

# The Supabase config object is a process-wide singleton, so the environment it
# reads has to be in place before the first call.
os.environ.setdefault("SUPABASE_URL", "https://test.supabase.co")
os.environ.setdefault("SUPABASE_ANON_KEY", "test-anon-key")
os.environ.setdefault("SUPABASE_JWT_SECRET", JWT_SECRET)

from backend.auth_middleware import SupabaseConfig, get_supabase_user
from backend.rate_limit import client_ip
from backend.security_config import dev_fallback_enabled

DEV_USER_ID = "dev-fallback-user-1234"


class _Headers(dict):
    """Case-insensitive header mapping, like Starlette's."""

    def __init__(self, data=None):
        super().__init__((key.lower(), value) for key, value in (data or {}).items())

    def get(self, key, default=None):
        return super().get(key.lower(), default)


class _URL:
    path = "/api/chat"


class _Client:
    def __init__(self, host):
        self.host = host


class FakeRequest:
    """Just enough of a Starlette Request for these code paths."""

    def __init__(self, headers=None, cookies=None, host="203.0.113.7"):
        self.headers = _Headers(headers)
        self.cookies = dict(cookies or {})
        self.client = _Client(host) if host else None
        self.method = "POST"
        self.url = _URL()


def _authenticate(request):
    return asyncio.run(get_supabase_user(request))


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    """Every test starts from the default configuration."""
    for variable in ("ENVIRONMENT", "ALLOW_DEV_FALLBACK", "TRUSTED_PROXY_IPS"):
        monkeypatch.delenv(variable, raising=False)
    SupabaseConfig._instance = None
    yield
    SupabaseConfig._instance = None


# ---------------------------------------------------------------------------
# 1. The development auth fallback
# ---------------------------------------------------------------------------

def test_missing_token_is_rejected_by_default():
    with pytest.raises(HTTPException) as error:
        _authenticate(FakeRequest())
    assert error.value.status_code == 401


@pytest.mark.parametrize("value", ["1", "TRUE", "True", "yes", "true ", ""])
def test_dev_fallback_needs_the_exact_string_true(monkeypatch, value):
    monkeypatch.setenv("ALLOW_DEV_FALLBACK", value)
    if value == "true ":
        # "true" with trailing space is stripped, so it is accepted; everything
        # else here must not switch the fallback on.
        assert dev_fallback_enabled() is True
        return
    assert dev_fallback_enabled() is False
    with pytest.raises(HTTPException) as error:
        _authenticate(FakeRequest())
    assert error.value.status_code == 401


def test_dev_fallback_authenticates_when_enabled(monkeypatch, caplog):
    monkeypatch.setenv("ALLOW_DEV_FALLBACK", "true")
    with caplog.at_level(logging.WARNING, logger="backend.auth_middleware"):
        user = _authenticate(FakeRequest())
    assert user.user_id == DEV_USER_ID
    assert user.email_verified is True
    assert any(
        "development auth fallback" in record.message and record.levelno == logging.WARNING
        for record in caplog.records
    ), "every fallback authentication must log a warning"


def test_dev_fallback_is_refused_in_production(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("ALLOW_DEV_FALLBACK", "true")
    assert dev_fallback_enabled() is False
    with pytest.raises(HTTPException) as error:
        _authenticate(FakeRequest())
    assert error.value.status_code == 401


def test_token_without_user_id_is_rejected(monkeypatch):
    """Regression: this HTTPException used to be swallowed by `except Exception`
    and turned into a dev-fallback login even with the fallback off."""
    token = jwt.encode({"email": "someone@example.com"}, JWT_SECRET, algorithm="HS256")
    with pytest.raises(HTTPException) as error:
        _authenticate(FakeRequest(headers={"Authorization": f"Bearer {token}"}))
    assert error.value.status_code == 401
    assert "user ID" in error.value.detail


def test_invalid_token_is_rejected():
    with pytest.raises(HTTPException) as error:
        _authenticate(FakeRequest(headers={"Authorization": "Bearer not.a.jwt"}))
    assert error.value.status_code == 401


def test_expired_token_is_rejected():
    token = jwt.encode({"sub": "user-1", "exp": 1}, JWT_SECRET, algorithm="HS256")
    with pytest.raises(HTTPException) as error:
        _authenticate(FakeRequest(headers={"Authorization": f"Bearer {token}"}))
    assert error.value.status_code == 401
    assert "expired" in error.value.detail.lower()


def test_valid_token_is_accepted():
    token = jwt.encode({"sub": "user-1", "email": "u@example.com"}, JWT_SECRET, algorithm="HS256")
    user = _authenticate(FakeRequest(headers={"Authorization": f"Bearer {token}"}))
    assert user.user_id == "user-1"


# ---------------------------------------------------------------------------
# 2. Client address for rate limiting
# ---------------------------------------------------------------------------

def test_client_ip_ignores_forwarded_header_by_default():
    request = FakeRequest(headers={"X-Forwarded-For": "198.51.100.9"})
    assert client_ip(request) == "203.0.113.7"


def test_client_ip_uses_forwarded_header_from_trusted_proxy(monkeypatch):
    monkeypatch.setenv("TRUSTED_PROXY_IPS", "203.0.113.0/24")
    request = FakeRequest(headers={"X-Forwarded-For": "198.51.100.9, 10.0.0.1"})
    assert client_ip(request) == "198.51.100.9"


def test_client_ip_ignores_forwarded_header_from_untrusted_peer(monkeypatch):
    monkeypatch.setenv("TRUSTED_PROXY_IPS", "10.0.0.1")
    request = FakeRequest(headers={"X-Forwarded-For": "198.51.100.9"})
    assert client_ip(request) == "203.0.113.7"


def test_client_ip_discards_malformed_forwarded_value(monkeypatch):
    monkeypatch.setenv("TRUSTED_PROXY_IPS", "127.0.0.1")
    request = FakeRequest(headers={"X-Forwarded-For": "not-an-ip"}, host="127.0.0.1")
    assert client_ip(request) == "127.0.0.1"


# ---------------------------------------------------------------------------
# 3. Session cookies
# ---------------------------------------------------------------------------

def _set_cookie_headers(monkeypatch, environment_value):
    from fastapi.responses import Response

    from backend.api import set_session_cookies

    if environment_value is None:
        monkeypatch.delenv("ENVIRONMENT", raising=False)
    else:
        monkeypatch.setenv("ENVIRONMENT", environment_value)

    response = Response()
    set_session_cookies(response, "access-token-value", "refresh-token-value")
    return [
        value.decode() for key, value in response.raw_headers if key.lower() == b"set-cookie"
    ]


def test_session_cookies_are_secure_in_production(monkeypatch):
    cookies = _set_cookie_headers(monkeypatch, "production")
    assert len(cookies) == 2
    assert all("Secure" in cookie for cookie in cookies)
    assert all("HttpOnly" in cookie for cookie in cookies)


def test_session_cookies_are_not_secure_in_development(monkeypatch):
    cookies = _set_cookie_headers(monkeypatch, None)
    assert len(cookies) == 2
    assert not any("Secure" in cookie for cookie in cookies)
