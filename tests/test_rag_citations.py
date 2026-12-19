import os
import sys
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.sources_catalog import verify_sources, resolve_source_metadata
from backend.generator import no_verified_source_response, strip_ungrounded_references


def test_verify_sources_strips_missing_non_https_and_unretrieved_urls():
    allowed = {
        "https://www.who.int/publications/i/item/9789241513067",
        "https://www.who.int/publications/i/item/9789241516570",
    }
    candidates = [
        {"title": "Missing URL", "publisher": "WHO", "url": ""},
        {"title": "Plain HTTP", "publisher": "WHO", "url": "http://www.who.int/item"},
        {"title": "Hallucinated URL", "publisher": "Fake", "url": "https://evil.example.com/fake"},
        {"title": "Valid 1", "publisher": "WHO", "url": "https://www.who.int/publications/i/item/9789241513067"},
        {"title": "Duplicate 1", "publisher": "WHO", "url": "https://www.who.int/publications/i/item/9789241513067"},
        {"title": "Valid 2", "publisher": "WHO", "url": "https://www.who.int/publications/i/item/9789241516570"},
    ]

    result = verify_sources(candidates, allowed_urls=allowed, max_items=5, retrieved_at="2026-12-19T00:00:00Z")
    assert len(result) == 2
    assert [r["url"] for r in result] == [
        "https://www.who.int/publications/i/item/9789241513067",
        "https://www.who.int/publications/i/item/9789241516570",
    ]
    assert all(r["retrieved_at"] == "2026-12-19T00:00:00Z" for r in result)


def test_verify_sources_caps_at_five():
    urls = [f"https://www.who.int/publications/doc-{i}" for i in range(8)]
    candidates = [{"title": f"Doc {i}", "publisher": "WHO", "url": u} for i, u in enumerate(urls)]
    result = verify_sources(candidates, allowed_urls=set(urls), max_items=5)
    assert len(result) == 5


def test_resolve_source_metadata_rejects_unverified_without_https():
    assert resolve_source_metadata({"source": "unknown.pdf", "url": ""}) is None
    assert resolve_source_metadata({"source": "unknown.pdf", "url": "http://example.com"}) is None


def test_no_verified_source_response_has_no_references_section():
    ar = no_verified_source_response("ما سبب ألم الكعب؟")
    assert "لم أجد مصدرًا موثوقًا" in ar
    assert "المراجع الطبية الداعمة" not in ar
    assert "Supporting References" not in ar

    en = no_verified_source_response("What causes heel pain?")
    assert "No verified trusted source" in en
    assert "Supporting References" not in en


def test_strip_ungrounded_references_removes_invented_section():
    raw = "إجابة طبية مبسطة.\n\n📚 المراجع الطبية الداعمة\n• مرجع مختلق"
    cleaned = strip_ungrounded_references(raw)
    assert cleaned == "إجابة طبية مبسطة."


def test_chat_endpoint_zero_retrieval_and_verified_sources():
    from backend.api import app
    from backend.auth_middleware import UserIdentity, get_verified_user

    app.dependency_overrides[get_verified_user] = lambda: UserIdentity(
        user_id="test-user-1",
        email="tester@nuvira.local",
        email_verified=True,
    )
    client = TestClient(app)

    try:
        # Case 1: Retriever returns no chunks -> explicit no-source answer, sources == []
        with patch("backend.generator.translate_to_english_medical_query", return_value="heel spur pain"), \
             patch("backend.api.metadata_aware_retrieve", return_value=[]), \
             patch("backend.api.rerank_evidence", return_value=[]):
            res_empty = client.post("/api/chat", json={"message": "What causes heel spur pain?"})
            assert res_empty.status_code == 200
            body = res_empty.json()
            assert body["sources"] == []
            assert "No verified trusted source" in body["answer"]
            assert "References" not in body["answer"]

        # Case 2: Retriever returns verified WHO chunk -> sources contains exact https object
        mock_chunk = {
            "text": "Anaemia prevalence and iron deficiency assessment.",
            "metadata": {
                "source": "data/pdfs/انيميا و فقر دم-eng.pdf",
                "title": "Nutritional anaemias: tools for effective prevention and control",
                "publisher": "World Health Organization (WHO)",
                "url": "https://www.who.int/publications/i/item/9789241513067",
            },
        }
        with patch("backend.generator.translate_to_english_medical_query", return_value="iron deficiency anemia"), \
             patch("backend.api.metadata_aware_retrieve", return_value=[mock_chunk]), \
             patch("backend.api.rerank_evidence", return_value=[mock_chunk]), \
             patch("backend.api.generate_clinical_answer", return_value="Iron deficiency causes anemia.\n\nSupporting References:\n- Fake"):
            res_ok = client.post("/api/chat", json={"message": "What is iron deficiency anemia?"})
            assert res_ok.status_code == 200
            body = res_ok.json()
            assert "Supporting References" not in body["answer"]
            assert len(body["sources"]) == 1
            src = body["sources"][0]
            assert src["title"] == "Nutritional anaemias: tools for effective prevention and control"
            assert src["publisher"] == "World Health Organization (WHO)"
            assert src["url"] == "https://www.who.int/publications/i/item/9789241513067"
            assert src["url"].startswith("https://")
            assert "retrieved_at" in src and src["retrieved_at"]
    finally:
        app.dependency_overrides.clear()
