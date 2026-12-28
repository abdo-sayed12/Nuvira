"""Unit and endpoint tests for Hugging Face Gradio Whisper transcription."""

import os
import sys
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.api import app
from backend.auth_middleware import UserIdentity, get_verified_user
from backend.stt import (
    _parse_gradio_sse,
    transcribe_audio_fast,
    transcribe_with_groq_whisper,
    transcribe_with_hf_whisper,
)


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

        with patch("backend.stt.transcribe_audio_fast", new=AsyncMock(return_value="عندي كحة")):
            ok = client.post("/api/transcribe", files={"file": ("clip.webm", b"audio-bytes", "audio/webm")})
            assert ok.status_code == 200
            assert ok.json() == {"text": "عندي كحة"}
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_transcribe_with_groq_whisper_posts_multipart_json():
    captured = {}

    class FakeResp:
        def __init__(self, json_data):
            self._json = json_data

        def raise_for_status(self):
            return None

        def json(self):
            return self._json

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, headers=None, files=None, data=None):
            captured["url"] = url
            captured["headers"] = headers
            captured["data"] = data
            return FakeResp(
                {
                    "text": "عندي اصدقاء في دماغي وواجع في عيني وقلم في بطني",
                    "segments": [{"no_speech_prob": 0.05, "avg_logprob": -0.25}],
                }
            )

    with patch.dict(os.environ, {"GROQ_API_KEY": "gsk_test_key"}), \
         patch("backend.stt.httpx.AsyncClient", FakeAsyncClient):
        result = await transcribe_with_groq_whisper(b"RIFFdemo", filename="voice.webm", content_type="audio/webm")

    assert result == "عندي صداع في دماغي ووجع في عيني وألم في بطني"
    assert captured["url"] == "https://api.groq.com/openai/v1/audio/transcriptions"
    assert captured["headers"] == {"Authorization": "Bearer gsk_test_key"}
    assert captured["data"]["model"] == "whisper-large-v3"
    assert captured["data"]["temperature"] == "0"
    assert captured["data"]["response_format"] == "verbose_json"
    assert "prompt" not in captured["data"]
    assert "language" not in captured["data"]


@pytest.mark.asyncio
async def test_transcribe_with_groq_whisper_drops_silence_hallucinations():
    class FakeResp:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "text": "ترجمة نانسي قنقر",
                "segments": [{"no_speech_prob": 0.85, "avg_logprob": -0.82}],
            }

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, *args, **kwargs):
            return FakeResp()

    with patch.dict(os.environ, {"GROQ_API_KEY": "gsk_test_key"}), \
         patch("backend.stt.httpx.AsyncClient", FakeAsyncClient):
        result = await transcribe_with_groq_whisper(b"RIFFdemo")

    assert result == ""


@pytest.mark.asyncio
async def test_transcribe_audio_fast_uses_groq_first_and_falls_back_to_hf():
    with patch.dict(os.environ, {"GROQ_API_KEY": "gsk_test_key"}), \
         patch("backend.stt.transcribe_with_groq_whisper", new=AsyncMock(return_value="fast text")) as groq_mock, \
         patch("backend.stt.transcribe_with_hf_whisper", new=AsyncMock(return_value="hf text")) as hf_mock:
        res = await transcribe_audio_fast(b"RIFFdemo")
        assert res == "fast text"
        groq_mock.assert_awaited_once()
        hf_mock.assert_not_called()

    with patch.dict(os.environ, {"GROQ_API_KEY": "gsk_test_key"}), \
         patch("backend.stt.transcribe_with_groq_whisper", new=AsyncMock(side_effect=RuntimeError("timeout"))), \
         patch("backend.stt.transcribe_with_hf_whisper", new=AsyncMock(return_value="hf fallback")) as hf_mock:
        res = await transcribe_audio_fast(b"RIFFdemo")
        assert res == "hf fallback"
        hf_mock.assert_awaited_once()
