"""Document, report, and vision extraction for Nuvira.

Extracts text from PDF and PPTX files locally when possible and delegates
scanned PDFs, medical report images, charts, and slides to the connected
Hugging Face Space (`Qwen/Qwen2.5-VL-3B-Instruct` + `pymupdf` + `python-pptx`).
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import io
import os
from typing import Optional

import httpx

from backend.stt import WHISPER_SPACE_URL, _hf_headers, _parse_gradio_sse

VISION_SPACE_URL = (
    os.getenv("VISION_SPACE_URL") or WHISPER_SPACE_URL or "https://codexteam-ai-models.hf.space"
).strip().rstrip("/")
VISION_TIMEOUT_SECONDS = float(os.getenv("VISION_TIMEOUT_SECONDS", "90"))
MAX_DOCUMENT_BYTES = 4 * 1024 * 1024  # 4 MB raw decoded cap (fits Vercel 4.5 MB body)
MAX_EXTRACTED_CHARS = 12000


def parse_data_url(file_base64: str) -> tuple[str, bytes]:
    """Decode a base64 data URL (or raw base64) into `(mime_type, raw_bytes)`."""
    raw = (file_base64 or "").strip()
    if not raw:
        raise ValueError("Attached file payload is empty")

    mime = "application/octet-stream"
    b64_part = raw
    if raw.startswith("data:") and "," in raw:
        header, b64_part = raw.split(",", 1)
        mime_spec = header[5:].split(";", 1)[0].strip().lower()
        if mime_spec:
            mime = mime_spec

    try:
        decoded = base64.b64decode(b64_part, validate=False)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Invalid base64 attachment") from exc

    if not decoded:
        raise ValueError("Attached file is empty")
    if len(decoded) > MAX_DOCUMENT_BYTES:
        raise ValueError("Attached file exceeds the 4 MB limit")
    return mime, decoded


def _extension_for_mime(mime: str) -> str:
    m = (mime or "").lower()
    if "pdf" in m:
        return ".pdf"
    if "presentationml" in m or "powerpoint" in m or "pptx" in m:
        return ".pptx"
    if "png" in m:
        return ".png"
    if "webp" in m:
        return ".webp"
    return ".jpg"


def _extract_pdf_text_local(pdf_bytes: bytes, max_pages: int = 15) -> str:
    """Try PyMuPDF first, then pypdf for fast selectable-text extraction."""
    try:
        import fitz  # type: ignore

        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        pages = []
        for idx, page in enumerate(doc):
            if idx >= max_pages:
                break
            txt = (page.get_text("text") or "").strip()
            if txt:
                pages.append(f"[Page {idx + 1}]\n{txt}")
        return "\n\n".join(pages)[:MAX_EXTRACTED_CHARS]
    except ImportError:
        pass
    except Exception as exc:
        print("PyMuPDF local extract error:", exc)

    try:
        import pypdf

        reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
        pages = []
        for idx, page in enumerate(reader.pages[:max_pages]):
            txt = (page.extract_text() or "").strip()
            if txt:
                pages.append(f"[Page {idx + 1}]\n{txt}")
        return "\n\n".join(pages)[:MAX_EXTRACTED_CHARS]
    except Exception as exc:
        print("pypdf local extract error:", exc)
        return ""


def _extract_pptx_text_local(pptx_bytes: bytes) -> str:
    """Extract slide text and tables via python-pptx if installed."""
    try:
        from pptx import Presentation  # type: ignore
    except ImportError:
        return ""

    try:
        prs = Presentation(io.BytesIO(pptx_bytes))
        slides_out = []
        for idx, slide in enumerate(prs.slides, start=1):
            lines = []
            for shape in slide.shapes:
                if shape.has_text_frame:
                    t = (shape.text_frame.text or "").strip()
                    if t:
                        lines.append(t)
                if shape.has_table:
                    for row in shape.table.rows:
                        cells = [c.text.strip() for c in row.cells if c.text.strip()]
                        if cells:
                            lines.append(" | ".join(cells))
            if lines:
                slides_out.append(f"[Slide {idx}]\n" + "\n".join(lines))
        return "\n\n".join(slides_out)[:MAX_EXTRACTED_CHARS]
    except Exception as exc:
        print("python-pptx local extract error:", exc)
        return ""


async def analyze_with_hf_vision(
    file_bytes: bytes,
    *,
    filename: str,
    content_type: str,
    question: str = "",
) -> str:
    """Send image/PDF/PPTX to the Hugging Face `Qwen2.5-VL-3B-Instruct` Space."""
    headers = _hf_headers()
    timeout = httpx.Timeout(VISION_TIMEOUT_SECONDS, connect=10.0)

    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        upload_resp = await client.post(
            f"{VISION_SPACE_URL}/gradio_api/upload",
            files={"files": (filename, file_bytes, content_type)},
            headers=headers,
        )
        upload_resp.raise_for_status()
        uploaded = upload_resp.json()
        if not isinstance(uploaded, list) or not uploaded or not isinstance(uploaded[0], str):
            raise RuntimeError("Unexpected upload response from Vision Space")
        remote_path = uploaded[0]

        call_resp = await client.post(
            f"{VISION_SPACE_URL}/gradio_api/call/analyze_document",
            json={
                "data": [
                    {
                        "path": remote_path,
                        "meta": {"_type": "gradio.FileData"},
                    },
                    (question or "").strip(),
                ]
            },
            headers={**headers, "Content-Type": "application/json"},
        )
        call_resp.raise_for_status()
        event_id = (call_resp.json() or {}).get("event_id")
        if not event_id:
            raise RuntimeError("Vision Space did not return an event_id")

        sse_resp = await client.get(
            f"{VISION_SPACE_URL}/gradio_api/call/analyze_document/{event_id}",
            headers=headers,
        )
        sse_resp.raise_for_status()
        return _parse_gradio_sse(sse_resp.text)


async def extract_document_context(
    file_base64: Optional[str],
    user_question: str = "",
) -> str:
    """Extract clean readable text / visual findings from any attached PDF, PPTX, or image."""
    if not file_base64:
        return ""

    mime, raw_bytes = parse_data_url(file_base64)
    ext = _extension_for_mime(mime)
    filename = f"attachment{ext}"

    if ext == ".pdf":
        local_text = await asyncio.to_thread(_extract_pdf_text_local, raw_bytes)
        if len(local_text.strip()) >= 120:
            return local_text
        # Sparse or scanned PDF: fall back to Qwen2.5-VL + PyMuPDF on HF Space
        try:
            vision_text = await analyze_with_hf_vision(
                raw_bytes,
                filename=filename,
                content_type="application/pdf",
                question=user_question,
            )
            if vision_text.strip():
                return f"{local_text}\n\n{vision_text}".strip()
        except Exception as exc:
            print("HF PDF vision fallback error:", exc)
        return local_text

    if ext == ".pptx":
        local_text = await asyncio.to_thread(_extract_pptx_text_local, raw_bytes)
        if len(local_text.strip()) >= 80:
            return local_text
        try:
            vision_text = await analyze_with_hf_vision(
                raw_bytes,
                filename=filename,
                content_type=mime,
                question=user_question,
            )
            if vision_text.strip():
                return f"{local_text}\n\n{vision_text}".strip()
        except Exception as exc:
            print("HF PPTX vision fallback error:", exc)
        return local_text

    # Image attachment (lab report photo, prescription, scan, etc.)
    try:
        return await analyze_with_hf_vision(
            raw_bytes,
            filename=filename,
            content_type=mime,
            question=user_question,
        )
    except Exception as exc:
        print("HF Image vision error:", exc)
        return ""
