"""Speech-to-text clients for Nuvira (Groq Whisper LPU primary + HF Space fallback).

Uses Groq `whisper-large-v3-turbo` for sub-second transcription when
`GROQ_API_KEY` is configured, and falls back transparently to the connected
Hugging Face Space `CODEXTeam/Ai-models` (`openai/whisper-large-v3-turbo`)
via Gradio's v6 HTTP upload + SSE call API.
"""

from __future__ import annotations

import json
import os
import re
from typing import Optional

import httpx

GROQ_TRANSCRIBE_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
GROQ_STT_MODEL = (os.getenv("GROQ_STT_MODEL") or "whisper-large-v3").strip()
GROQ_STT_TIMEOUT_SECONDS = float(os.getenv("GROQ_STT_TIMEOUT_SECONDS", "20"))
WHISPER_MEDICAL_PROMPT = (
    "استشارة طبية بالعامية المصرية والفصحى: عندي صداع في دماغي، وجع في عيني، "
    "ألم في بطني، ألم في صدري، دوخة، زغللة، كحة، سخونية، ضغط الدم، السكر، "
    "حساسية، ضيق تنفس، غثيان، قيء، إمساك، إسهال، التهاب، دواء، أعراض. "
    "Medical question: headache, eye pain, stomach pain, chest pain, fever, cough, dizziness."
)

_AR_PHONETIC_FIXES: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?:^|(?<=[\sو]))[أإا]صدقاء(?=\s+(?:في\s+|ب)(?:دماغ|راس|رأس))"), "صداع"),
    (re.compile(r"(?:^|(?<=[\sو]))قلم(?=\s+في\s+(?:بطن|صدر|راس|رأس|دماغ|عين|ظهر|ضهر|معد|حلق|رقب|مفاصل|ركب|رجل|يد|ايد|إيد))"), "ألم"),
    (re.compile(r"(?:^|(?<=[\sو]))واجع(?=\s+في\b)"), "وجع"),
)


def _clean_asr_transcript(text: str) -> str:
    cleaned = (text or "").strip()
    if not cleaned:
        return ""
    for pattern, repl in _AR_PHONETIC_FIXES:
        cleaned = pattern.sub(repl, cleaned)
    return cleaned


def _is_silence_hallucination(payload: dict) -> bool:
    segments = payload.get("segments")
    if not isinstance(segments, list) or not segments:
        return False
    return all(
        float(seg.get("no_speech_prob") or 0.0) > 0.70
        and float(seg.get("avg_logprob") or 0.0) < -0.65
        for seg in segments
        if isinstance(seg, dict)
    )

WHISPER_SPACE_URL = (
    os.getenv("WHISPER_SPACE_URL") or "https://codexteam-ai-models.hf.space"
).strip().rstrip("/")

MAX_AUDIO_BYTES = 15 * 1024 * 1024  # 15 MB
WHISPER_TIMEOUT_SECONDS = float(os.getenv("WHISPER_TIMEOUT_SECONDS", "60"))


def _validate_audio_payload(
    audio_bytes: bytes,
    filename: str = "recording.webm",
    content_type: str = "audio/webm",
) -> tuple[str, str]:
    if not audio_bytes:
        raise ValueError("Audio payload is empty")
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise ValueError("Audio file exceeds maximum size of 15 MB")

    safe_name = os.path.basename(filename or "recording.webm") or "recording.webm"
    safe_mime = (content_type or "audio/webm").split(";")[0].strip() or "audio/webm"
    return safe_name, safe_mime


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


async def transcribe_with_groq_whisper(
    audio_bytes: bytes,
    *,
    filename: str = "recording.webm",
    content_type: str = "audio/webm",
) -> str:
    """Transcribe audio via Groq full `whisper-large-v3` with medical domain conditioning."""
    safe_name, safe_mime = _validate_audio_payload(audio_bytes, filename, content_type)
    api_key = (os.getenv("GROQ_API_KEY") or "").strip()
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not configured")

    timeout = httpx.Timeout(GROQ_STT_TIMEOUT_SECONDS, connect=8.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(
            GROQ_TRANSCRIBE_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            files={"file": (safe_name, audio_bytes, safe_mime)},
            data={
                "model": GROQ_STT_MODEL,
                "temperature": "0",
                "prompt": WHISPER_MEDICAL_PROMPT,
                "response_format": "verbose_json",
            },
        )
        resp.raise_for_status()
        payload = resp.json() or {}
        if _is_silence_hallucination(payload):
            return ""
        return _clean_asr_transcript(str(payload.get("text") or ""))


async def transcribe_with_hf_whisper(
    audio_bytes: bytes,
    *,
    filename: str = "recording.webm",
    content_type: str = "audio/webm",
) -> str:
    """Upload audio to the Hugging Face Whisper Space and return transcribed text."""
    safe_name, safe_mime = _validate_audio_payload(audio_bytes, filename, content_type)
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


async def transcribe_audio_fast(
    audio_bytes: bytes,
    *,
    filename: str = "recording.webm",
    content_type: str = "audio/webm",
) -> str:
    """Transcribe via Groq Whisper LPU first, falling back to the HF Whisper Space."""
    _validate_audio_payload(audio_bytes, filename, content_type)

    if (os.getenv("GROQ_API_KEY") or "").strip():
        try:
            return await transcribe_with_groq_whisper(
                audio_bytes,
                filename=filename,
                content_type=content_type,
            )
        except Exception as err:
            print(f"Groq Whisper fast STT failed ({err}); falling back to HF Space")

    return await transcribe_with_hf_whisper(
        audio_bytes,
        filename=filename,
        content_type=content_type,
    )
