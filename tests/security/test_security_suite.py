"""Security regression suite for rate limiting, auth boundaries, validation, headers, CORS, and cookies."""

import os
import sys
from unittest.mock import patch

import pytest
from fastapi.responses import Response
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from backend import api as api_module
from backend import rate_limit
from backend.auth_middleware import UserIdentity, get_verified_user


@pytest.fixture(autouse=True)
def _reset_rate_limit_state():
    rate_limit._request_history.clear()
    rate_limit._daily_counts.clear()
    yield
    rate_limit._request_history.clear()
    rate_limit._daily_counts.clear()
    api_module.app.dependency_overrides.clear()


client = TestClient(api_module.app)


class TestRateLimiting:
    def test_health_endpoint_not_rate_limited_under_normal_load(self):
        for _ in range(50):
            res = client.get("/health/live")
            assert res.status_code == 200

    def test_auth_limiter_triggers_429_over_configured_limit(self):
        limit = rate_limit.RATE_LIMIT_CONFIG["auth"]["limit"]
        # Use a dedicated IP key via /api/auth/logout or /api/auth/session GET
        for _ in range(limit):
            res = client.get("/api/auth/session", headers={"X-Forwarded-For": "10.0.0.99"})
            assert res.status_code != 429
        over = client.get("/api/auth/session", headers={"X-Forwarded-For": "10.0.0.99"})
        assert over.status_code == 429
        assert "Retry-After" in over.headers

    def test_feedback_rate_limit(self):
        api_module.app.dependency_overrides[get_verified_user] = lambda: UserIdentity(
            user_id="rl-feedback-user",
            email="rl@nuvira.local",
            email_verified=True,
        )
        limit = rate_limit.RATE_LIMIT_CONFIG["feedback"]["limit"]
        for _ in range(limit):
            res = client.post(
                "/api/feedback",
                json={"message_id": "550e8400-e29b-41d4-a716-446655440000", "feedback": "up"},
            )
            assert res.status_code != 429
        over = client.post(
            "/api/feedback",
            json={"message_id": "550e8400-e29b-41d4-a716-446655440000", "feedback": "up"},
        )
        assert over.status_code == 429
        assert "Retry-After" in over.headers


class TestAuthenticationBoundary:
    def test_no_authorization_header(self):
        res = client.get("/api/auth/session")
        assert res.status_code == 401

    def test_malformed_bearer_token(self):
        res = client.get("/api/auth/session", headers={"Authorization": "Bearer not.a.jwt"})
        assert res.status_code == 401

    def test_alg_none_attack(self):
        token = "eyJhbGciOiJub25lIn0.eyJzdWIiOiIxMjM0NTY3ODkwIn0."
        res = client.get("/api/auth/session", headers={"Authorization": f"Bearer {token}"})
        assert res.status_code == 401

    def test_empty_bearer_token(self):
        res = client.get("/api/auth/session", headers={"Authorization": "Bearer"})
        assert res.status_code == 401


class TestInputValidation:
    def _auth(self):
        api_module.app.dependency_overrides[get_verified_user] = lambda: UserIdentity(
            user_id="val-user",
            email="val@nuvira.local",
            email_verified=True,
        )

    def test_empty_message_rejected(self):
        self._auth()
        res = client.post("/api/chat", json={"message": ""})
        assert res.status_code == 422

    def test_oversized_message_rejected(self):
        self._auth()
        res = client.post("/api/chat", json={"message": "a" * 10000})
        assert res.status_code == 422

    def test_invalid_type_rejected(self):
        self._auth()
        res = client.post("/api/chat", json={"message": 123})
        assert res.status_code == 422

    def test_unexpected_fields_rejected(self):
        self._auth()
        res = client.post("/api/chat", json={"message": "hi", "extra": "vuln"})
        assert res.status_code == 422

    def test_null_field_rejected(self):
        self._auth()
        res = client.post("/api/chat", json={"message": None})
        assert res.status_code == 422

    def test_invalid_uuid_rejected(self):
        self._auth()
        res = client.post("/api/feedback", json={"message_id": "not-a-uuid", "feedback": "up"})
        assert res.status_code == 422

    def test_invalid_enum_rejected(self):
        self._auth()
        res = client.post(
            "/api/feedback",
            json={"message_id": "550e8400-e29b-41d4-a716-446655440000", "feedback": "sideways"},
        )
        assert res.status_code == 422


class TestSecurityHeaders:
    def test_security_headers_present(self):
        res = client.get("/health/live")
        assert res.headers.get("X-Content-Type-Options") == "nosniff"
        assert res.headers.get("X-Frame-Options") == "DENY"
        assert res.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"


class TestCORS:
    def test_allowed_origin(self):
        origin = api_module.CORS_ORIGINS[0]
        res = client.options(
            "/api/chat",
            headers={"Origin": origin, "Access-Control-Request-Method": "POST"},
        )
        assert res.status_code == 200
        assert origin in res.headers.get("Access-Control-Allow-Origin", "")

    def test_malicious_origin_rejected(self):
        res = client.options(
            "/api/chat",
            headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "POST"},
        )
        assert "evil.example" not in res.headers.get("Access-Control-Allow-Origin", "")


class TestSessionCookies:
    def test_cookies_httponly_secure_in_production_mode(self):
        response = Response()
        with patch.object(api_module, "COOKIE_SECURE", True):
            api_module.set_session_cookies(response, "test_access", "test_refresh")

        cookies = response.headers.get("set-cookie", "")
        assert "HttpOnly" in cookies
        assert "Secure" in cookies
        assert "samesite=lax" in cookies.lower()
