"""Tests for Nuvira document, PDF, PPTX, and Qwen2.5-VL vision extraction."""

import base64
import os
import sys
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.api import app
from backend.auth_middleware import UserIdentity, get_verified_user
from backend.document_vision import (
    MAX_DOCUMENT_BYTES,
    analyze_with_hf_vision,
    extract_document_context,
    parse_data_url,
)


def test_parse_data_url_validates_and_decodes():
    raw = b"hello report"
    b64 = base64.b64encode(raw).decode("ascii")
    mime, decoded = parse_data_url(f"data:application/pdf;base64,{b64}")
    assert mime == "application/pdf"
    assert decoded == raw

    with pytest.raises(ValueError, match="empty"):
        parse_data_url("")

    oversized = base64.b64encode(b"x" * (MAX_DOCUMENT_BYTES + 1)).decode("ascii")
    with pytest.raises(ValueError, match="4 MB"):
        parse_data_url(f"data:image/jpeg;base64,{oversized}")


@pytest.mark.asyncio
async def test_analyze_with_hf_vision_calls_analyze_document():
    captured = {}

    class FakeResp:
        def __init__(self, json_data=None, text=""):
            self._json = json_data
            self.text = text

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

        async def post(self, url, files=None, json=None, headers=None):
            if url.endswith("/gradio_api/upload"):
                return FakeResp(json_data=["/tmp/gradio/lab.jpg"])
            if url.endswith("/gradio_api/call/analyze_document"):
                captured["call_json"] = json
                return FakeResp(json_data={"event_id": "evt-vl-1"})
            raise AssertionError(f"Unexpected POST {url}")

        async def get(self, url, headers=None):
            assert url.endswith("/gradio_api/call/analyze_document/evt-vl-1")
            return FakeResp(text='event: complete\ndata: ["1. HbA1c: 6.4% (Borderline)\\n2. Fasting Glucose: 112 mg/dL"]\n\n')

    with patch("backend.document_vision.httpx.AsyncClient", FakeAsyncClient):
        out = await analyze_with_hf_vision(
            b"fake-img",
            filename="lab.jpg",
            content_type="image/jpeg",
            question="اقرأ التحليل ده",
        )

    assert "HbA1c: 6.4%" in out
    assert captured["call_json"]["data"][0]["path"] == "/tmp/gradio/lab.jpg"
    assert captured["call_json"]["data"][1] == "اقرأ التحليل ده"


@pytest.mark.asyncio
async def test_extract_document_context_routes_scanned_pdf_and_images_to_vision():
    img_b64 = "data:image/jpeg;base64," + base64.b64encode(b"img-bytes").decode("ascii")
    with patch(
        "backend.document_vision.analyze_with_hf_vision",
        new=AsyncMock(return_value="1. Hemoglobin: 13.5 g/dL"),
    ) as vision_mock:
        res = await extract_document_context(img_b64, "حلل التقرير")
        assert "Hemoglobin: 13.5" in res
        vision_mock.assert_awaited_once()

    pdf_b64 = "data:application/pdf;base64," + base64.b64encode(b"%PDF-scanned").decode("ascii")
    with patch("backend.document_vision._extract_pdf_text_local", return_value=""), \
         patch(
             "backend.document_vision.analyze_with_hf_vision",
             new=AsyncMock(return_value="1. WBC: 7.2 x10^9/L"),
         ) as vision_pdf_mock:
        res_pdf = await extract_document_context(pdf_b64, "اقرأ التقرير")
        assert "WBC: 7.2" in res_pdf
        vision_pdf_mock.assert_awaited_once()


def test_chat_endpoint_merges_extracted_report_and_passes_no_dead_vision_image():
    app.dependency_overrides[get_verified_user] = lambda: UserIdentity(
        user_id="doc-user",
        email="doc@nuvira.local",
        email_verified=True,
    )
    img_b64 = "data:image/jpeg;base64," + base64.b64encode(b"img-bytes").decode("ascii")
    # Also ensure a large >4000-char extracted report does NOT trigger AI_MAX_QUERY_CHARS 422!
    large_report = "1. Vitamin D: 18 ng/mL (Low)\n" + ("Lab detail row. " * 400)
    try:
        with patch("backend.api.enforce", new=AsyncMock(return_value=None)), \
             patch("backend.document_vision.analyze_with_hf_vision", new=AsyncMock(return_value=large_report)), \
             patch("backend.generator.translate_to_english_medical_query", return_value="Vitamin D 18 ng/mL"), \
             patch("backend.api.retrieve_with_corpora", return_value={"publisher_chunks": [], "corpus_chunks": []}), \
             patch("backend.api.rerank_evidence", return_value=[]), \
             patch("backend.api.search_verified_medical_web", return_value=[]), \
             patch("backend.api.generate_clinical_answer", return_value="1. التقرير يوضح انخفاض فيتامين د (18 ng/mL).") as gen_mock:
            client = TestClient(app)
            resp = client.post(
                "/api/chat",
                json={"message": "اقرأ لي التحليل ده", "file_base64": img_b64},
            )
            assert resp.status_code == 200
            body = resp.json()
            assert "18 ng/mL" in body["answer"]
            called_msg = gen_mock.call_args.args[0]
            called_image = gen_mock.call_args.args[2]
            called_doc = gen_mock.call_args.args[4]
            assert called_msg == "اقرأ لي التحليل ده"
            assert "Vitamin D: 18 ng/mL" in called_doc
            assert len(called_doc) > 4000
            assert called_image is None
    finally:
        app.dependency_overrides.clear()
