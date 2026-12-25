"""Security suite: rate limiting, authentication boundary, validation, headers.

These tests run the real application. Only the heavy collaborators are replaced,
through FastAPI's dependency overrides, so nothing here downloads a model.
"""

import pytest
from fastapi.testclient import TestClient

from backend.api import app
from backend.auth_middleware import get_verified_user
from backend.providers import get_chat_service
from backend.services.chat_service import ChatAnswer
from backend.services.session import set_session_cookies


class TestRateLimiting:
    def test_health_endpoint_not_rate_limited(self, client):
        for _ in range(100):
            assert client.get("/health/live").status_code == 200

    def test_auth_endpoint_rate_limit(self):
        # POST /api/auth/session is exempt from the limiter, GET is not.
        client = TestClient(app)
        for i in range(10):
            assert client.get("/api/auth/session").status_code == 401, f"request {i + 1}"

        response = client.get("/api/auth/session")
        assert response.status_code == 429
        assert "Retry-After" in response.headers

    def test_ai_chat_rate_limit(self, chat_client):
        for i in range(20):
            response = chat_client.post("/api/chat", json={"message": f"test message {i}"})
            assert response.status_code == 200, f"request {i + 1}: {response.text}"

        response = chat_client.post("/api/chat", json={"message": "test message 21"})
        assert response.status_code == 429
        assert "Retry-After" in response.headers

    def test_feedback_rate_limit(self, feedback_client):
        for i in range(30):
            response = feedback_client.post(
                "/api/feedback",
                json={"message_id": "550e8400-e29b-41d4-a716-446655440000", "feedback": "up"},
            )
            assert response.status_code == 200, f"request {i + 1}: {response.text}"

        response = feedback_client.post(
            "/api/feedback",
            json={"message_id": "550e8400-e29b-41d4-a716-446655440000", "feedback": "up"},
        )
        assert response.status_code == 429
        assert "Retry-After" in response.headers


class TestAuthenticationBoundary:
    def test_no_authorization_header(self):
        response = TestClient(app).get("/api/auth/session")
        assert response.status_code == 401

    def test_malformed_bearer_token(self):
        response = TestClient(app).get(
            "/api/auth/session", headers={"Authorization": "Bearer not.a.jwt"}
        )
        assert response.status_code == 401

    def test_alg_none_attack(self):
        token = "eyJhbGciOiJub25lIn0.eyJzdWIiOiIxMjM0NTY3ODkwIn0."
        response = TestClient(app).get(
            "/api/auth/session", headers={"Authorization": f"Bearer {token}"}
        )
        assert response.status_code == 401

    def test_empty_bearer_token(self):
        response = TestClient(app).get(
            "/api/auth/session", headers={"Authorization": "Bearer"}
        )
        assert response.status_code == 401

    def test_session_establish_rejects_invalid_token(self):
        response = TestClient(app).post(
            "/api/auth/session",
            json={"access_token": "not-a-token", "refresh_token": "not-a-token"},
        )
        assert response.status_code == 200
        assert response.json() == {"authenticated": False}

    def test_session_establish_requires_both_tokens(self):
        response = TestClient(app).post(
            "/api/auth/session", json={"access_token": "not-a-token"}
        )
        assert response.json() == {"authenticated": False}


class TestInputValidation:
    def test_empty_message_rejected(self, chat_client):
        assert chat_client.post("/api/chat", json={"message": ""}).status_code == 422

    def test_oversized_message_rejected(self, chat_client):
        assert chat_client.post("/api/chat", json={"message": "a" * 10000}).status_code == 422

    def test_invalid_type_rejected(self, chat_client):
        assert chat_client.post("/api/chat", json={"message": 123}).status_code == 422

    def test_unexpected_fields_rejected(self, chat_client):
        response = chat_client.post("/api/chat", json={"message": "hi", "extra": "vuln"})
        assert response.status_code == 422

    def test_null_field_rejected(self, chat_client):
        assert chat_client.post("/api/chat", json={"message": None}).status_code == 422

    def test_invalid_uuid_rejected(self, client):
        response = client.post(
            "/api/feedback", json={"message_id": "not-a-uuid", "feedback": "up"}
        )
        assert response.status_code == 422

    def test_invalid_enum_rejected(self, client):
        response = client.post(
            "/api/feedback",
            json={"message_id": "550e8400-e29b-41d4-a716-446655440000", "feedback": "sideways"},
        )
        assert response.status_code == 422


class TestSecurityHeaders:
    def test_security_headers_present(self, client):
        response = client.get("/health/live")
        assert response.headers.get("X-Content-Type-Options") == "nosniff"
        assert response.headers.get("X-Frame-Options") == "DENY"
        assert response.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"


class TestCORS:
    def test_allowed_origin(self, client):
        response = client.options(
            "/api/chat",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "POST",
            },
        )
        assert response.status_code == 200
        assert "http://localhost:5173" in response.headers.get("Access-Control-Allow-Origin", "")

    def test_malicious_origin_rejected(self, client):
        response = client.options(
            "/api/chat",
            headers={
                "Origin": "http://evil.example",
                "Access-Control-Request-Method": "POST",
            },
        )
        assert "evil.example" not in response.headers.get("Access-Control-Allow-Origin", "")


class TestSessionCookies:
    def test_cookies_are_httponly_and_lax(self):
        from fastapi.responses import Response

        response = Response()
        set_session_cookies(response, "test_access", "test_refresh")
        cookies = response.headers.get("set-cookie", "")
        assert "HttpOnly" in cookies
        assert "SameSite=lax" in cookies

    def test_cookies_are_secure_in_production(self):
        # Tests run as ENVIRONMENT=production, so the Secure flag must be set.
        from fastapi.responses import Response

        response = Response()
        set_session_cookies(response, "test_access", "test_refresh")
        assert "Secure" in response.headers.get("set-cookie", "")

    def test_cookies_are_not_secure_in_development(self, monkeypatch):
        # A Secure cookie would never be sent over plain HTTP on a laptop.
        from fastapi.responses import Response

        monkeypatch.setenv("ENVIRONMENT", "development")
        response = Response()
        set_session_cookies(response, "test_access", "test_refresh")
        assert "Secure" not in response.headers.get("set-cookie", "")
