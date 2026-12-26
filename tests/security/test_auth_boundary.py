"""Authentication boundary tests against the FastAPI ASGI app."""

import os
import sys

import httpx
import pytest

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from backend.api import app


@pytest.mark.asyncio
async def test_no_auth():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/auth/session")
        assert resp.status_code == 401, f"Expected 401 for no auth, got {resp.status_code}"


@pytest.mark.asyncio
async def test_empty_bearer():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/auth/session", headers={"Authorization": "Bearer a"})
        assert resp.status_code == 401, f"Expected 401 for invalid bearer, got {resp.status_code}"


@pytest.mark.asyncio
async def test_malformed_jwt():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/auth/session", headers={"Authorization": "Bearer not.a.jwt"})
        assert resp.status_code == 401, f"Expected 401 for malformed JWT, got {resp.status_code}"


@pytest.mark.asyncio
async def test_alg_none():
    token = "eyJhbGciOiJub25lIn0.eyJzdWIiOiIxMjM0NTY3ODkwIn0."
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/auth/session", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 401, f"Expected 401 for alg:none, got {resp.status_code}"
