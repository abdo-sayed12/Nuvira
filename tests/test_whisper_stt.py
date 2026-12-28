"""Unit and endpoint tests for Hugging Face Gradio Whisper transcription."""

import os
import sys
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.api import app
from backend.auth_middleware import UserIdentity, get_verified_user
from backend.stt import _parse_gradio_sse, transcribe_with_hf_whisper


def test_parse_gradio_sse_extracts_text_and_handles_error():
    sse_ok = (
        "event: heartbeat\n"
        "data: null\n\n"
        "event: complete\n"
        'data: ["عندي صداع بسيط"]\n\n'
    )
    assert _parse_gradio_sse(sse_ok) == "عندي صداع بسيط"

    sse_err = "event: error\ndata: ZeroGPU quota exceeded\n\n"
    with pytest.raises(RuntimeError, match="Whisper Space error"):
        _parse_gradio_sse(sse_err)


@pytest.mark.asyncio
async def test_transcribe_with_hf_whisper_uploads_calls_and_parses():
    class FakeResp:
        def __init__(self, status_code=200, json_data=None, text=""):
            self.status_code = status_code
            self._json = json_data
            self.text = text

        def raise_for_status(self):
            return None

        def json(self):
            return self._json

    captured = {}

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, files=None, json=None, headers=None):
            if url.endswith("/gradio_api/upload"):
                captured["upload_headers"] = headers
                return FakeResp(json_data=["/tmp/gradio/abc/rec.webm"])
            if url.endswith("/gradio_api/call/transcribe"):
                captured["call_json"] = json
                return FakeResp(json_data={"event_id": "evt-123"})
            raise AssertionError(f"Unexpected POST {url}")

        async def get(self, url, headers=None):
            assert url.endswith("/gradio_api/call/transcribe/evt-123")
            return FakeResp(text='event: complete\ndata: ["What causes migraine?"]\n\n')

    with patch.dict(os.environ, {"HF_TOKEN": "hf_test_token"}), \
         patch("backend.stt.httpx.AsyncClient", FakeAsyncClient):
        result = await transcribe_with_hf_whisper(b"RIFFdemo", filename="voice.webm", content_type="audio/webm")

    assert result == "What causes migraine?"
    assert captured["upload_headers"] == {"X-HF-Authorization": "Bearer hf_test_token"}
    assert captured["call_json"]["data"][0]["path"] == "/tmp/gradio/abc/rec.webm"


def test_transcribe_endpoint_requires_auth_and_returns_text():
    app.dependency_overrides.clear()
    client = TestClient(app)

    unauth = client.post("/api/transcribe", files={"file": ("clip.webm", b"abc", "audio/webm")})
    assert unauth.status_code == 401

    app.dependency_overrides[get_verified_user] = lambda: UserIdentity(
        user_id="stt-user",
        email="stt@nuvira.local",
        email_verified=True,
    )
    try:
        empty = client.post("/api/transcribe", files={"file": ("empty.webm", b"", "audio/webm")})
        assert empty.status_code == 400

        with patch("backend.stt.transcribe_with_hf_whisper", new=AsyncMock(return_value="عندي كحة")):
            ok = client.post("/api/transcribe", files={"file": ("clip.webm", b"audio-bytes", "audio/webm")})
            assert ok.status_code == 200
            assert ok.json() == {"text": "عندي كحة"}
    finally:
        app.dependency_overrides.clear()
