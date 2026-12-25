"""Authentication red-team cases against the app itself.

The previous version of this file called a server on 127.0.0.1:8000, so it only
worked while the developer had one running. It now uses the app directly.
"""

import pytest
from fastapi.testclient import TestClient

from backend.api import app

FORGED_NONE_ALG = "eyJhbGciOiJub25lIn0.eyJzdWIiOiIxMjM0NTY3ODkwIn0."


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer"},
        {"Authorization": "Bearer a"},
        {"Authorization": "Bearer not.a.jwt"},
        {"Authorization": f"Bearer {FORGED_NONE_ALG}"},
    ],
)
def test_unauthenticated_requests_are_rejected(headers):
    response = TestClient(app).get("/api/auth/session", headers=headers)
    assert response.status_code == 401, response.text
