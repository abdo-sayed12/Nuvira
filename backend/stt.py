"""Hugging Face Gradio Whisper speech-to-text client for Nuvira.

Connects to the public Hugging Face Space `CODEXTeam/Ai-models` running
`openai/whisper-large-v3-turbo` via Gradio's v6 HTTP upload + SSE call API.
"""

from __future__ import annotations

import json
import os
from typing import Optional

import httpx

WHISPER_SPACE_URL = (
    os.getenv("WHISPER_SPACE_URL") or "https://codexteam-ai-models.hf.space"
).strip().rstrip("/")

MAX_AUDIO_BYTES = 15 * 1024 * 1024  # 15 MB
WHISPER_TIMEOUT_SECONDS = float(os.getenv("WHISPER_TIMEOUT_SECONDS", "60"))


def _hf_headers() -> dict[str, str]:
    token = (os.getenv("HF_TOKEN") or "").strip()
    if token:
        return {"X-HF-Authorization": f"Bearer {token}"}
    return {}


def _parse_gradio_sse(sse_text: str) -> str:
    """Extract the transcribed text from a Gradio v6 `/gradio_api/call/...` SSE response."""
    current_event = ""
    last_error: Optional[str] = None

    for raw_line in (sse_text or "").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("event:"):
            current_event = line.split(":", 1)[1].strip().lower()
            continue
        if not line.startswith("data:"):
            continue

        raw_data = line.split(":", 1)[1].strip()
        if current_event == "error":
            last_error = raw_data or "Whisper transcription error"
            continue
        if current_event != "complete":
            continue

        try:
            payload = json.loads(raw_data)
        except json.JSONDecodeError as exc:
            raise RuntimeError("Invalid JSON payload from Whisper Space") from exc

        if isinstance(payload, list) and payload:
            first = payload[0]
            if isinstance(first, str):
                return first.strip()
            if isinstance(first, dict) and isinstance(first.get("text"), str):
                return first["text"].strip()
        if isinstance(payload, dict) and isinstance(payload.get("text"), str):
            return payload["text"].strip()
        return ""

    if last_error:
        raise RuntimeError(f"Whisper Space error: {last_error}")
    raise RuntimeError("Whisper Space returned no completion event")


async def transcribe_with_hf_whisper(
    audio_bytes: bytes,
    *,
    filename: str = "recording.webm",
    content_type: str = "audio/webm",
) -> str:
    """Upload audio to the Hugging Face Whisper Space and return transcribed text."""
    if not audio_bytes:
        raise ValueError("Audio payload is empty")
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise ValueError("Audio file exceeds maximum size of 15 MB")

    safe_name = os.path.basename(filename or "recording.webm") or "recording.webm"
    safe_mime = (content_type or "audio/webm").split(";")[0].strip() or "audio/webm"
    headers = _hf_headers()
    timeout = httpx.Timeout(WHISPER_TIMEOUT_SECONDS, connect=10.0)

    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        # 1. Upload audio to Gradio temp storage
        upload_resp = await client.post(
            f"{WHISPER_SPACE_URL}/gradio_api/upload",
            files={"files": (safe_name, audio_bytes, safe_mime)},
            headers=headers,
        )
        upload_resp.raise_for_status()
        uploaded = upload_resp.json()
        if not isinstance(uploaded, list) or not uploaded or not isinstance(uploaded[0], str):
            raise RuntimeError("Unexpected upload response from Whisper Space")
        remote_path = uploaded[0]

        # 2. Enqueue transcription job on `/transcribe`
        call_resp = await client.post(
            f"{WHISPER_SPACE_URL}/gradio_api/call/transcribe",
            json={
                "data": [
                    {
                        "path": remote_path,
                        "meta": {"_type": "gradio.FileData"},
                    }
                ]
            },
            headers={**headers, "Content-Type": "application/json"},
        )
        call_resp.raise_for_status()
        event_id = (call_resp.json() or {}).get("event_id")
        if not event_id:
            raise RuntimeError("Whisper Space did not return an event_id")

        # 3. Read SSE result stream
        sse_resp = await client.get(
            f"{WHISPER_SPACE_URL}/gradio_api/call/transcribe/{event_id}",
            headers=headers,
        )
        sse_resp.raise_for_status()
        return _parse_gradio_sse(sse_resp.text)
