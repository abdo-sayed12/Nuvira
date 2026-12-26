import os
import sys
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.sources_catalog import verify_sources, resolve_source_metadata
from backend.generator import no_verified_source_response, strip_ungrounded_references
from backend.external_sources import search_verified_medical_web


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
        # Case 1: Local + external retrievers return no chunks -> explicit no-source notice + helpful general answer, sources == []
        with patch("backend.generator.translate_to_english_medical_query", return_value="heel spur pain"), \
             patch("backend.api.metadata_aware_retrieve", return_value=[]), \
             patch("backend.api.rerank_evidence", return_value=[]), \
             patch("backend.api.search_verified_medical_web", return_value=[]), \
             patch("backend.api.generate_clinical_answer", return_value="General safe guidance follows.\n\nSupporting References:\n- Fake"):
            res_empty = client.post("/api/chat", json={"message": "What causes hiccups?"})
            assert res_empty.status_code == 200
            body = res_empty.json()
            assert body["sources"] == []
            assert "No verified trusted source" in body["answer"]
            assert "General safe guidance follows." in body["answer"]
            assert "Supporting References" not in body["answer"]

        # Case 2: English answer -> returns ONLY English MedlinePlus/NIH links (never Arabic catalog links)
        ext_chunk = {
            "text": "Tension headaches are the most common type of headache.",
            "metadata": {
                "url": "https://medlineplus.gov/tensionheadache.html",
                "title": "Tension Headache",
                "publisher": "MedlinePlus (National Library of Medicine / NIH)",
            },
        }
        with patch("backend.generator.translate_to_english_medical_query", return_value="tension headache"), \
             patch("backend.api.metadata_aware_retrieve", return_value=[]), \
             patch("backend.api.rerank_evidence", return_value=[]), \
             patch("backend.api.search_verified_medical_web", return_value=[ext_chunk]), \
             patch("backend.api.generate_clinical_answer", return_value="Tension headaches and diabetes advice in English."):
            res_ext = client.post("/api/chat", json={"message": "What causes tension headache and diabetes?"})
            assert res_ext.status_code == 200
            body_ext = res_ext.json()
            ext_urls = [s["url"] for s in body_ext["sources"]]
            # Retrieved evidence leads; the English catalog may follow it.
            assert ext_urls[0] == "https://medlineplus.gov/tensionheadache.html"
            assert all("/ar/" not in url and "moh.gov.sa" not in url and "sfda.gov.sa" not in url for url in ext_urls)
            assert len(ext_urls) <= 5

        # Case 3: English answer with retrieved WHO chunk -> returns ONLY English WHO source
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
            urls = [s["url"] for s in body["sources"]]
            assert urls[0] == "https://www.who.int/publications/i/item/9789241513067"
            assert body["sources"][0]["title"] == "Nutritional anaemias: tools for effective prevention and control"
            assert body["sources"][0]["publisher"] == "World Health Organization (WHO)"
            assert body["sources"][0]["retrieved_at"]
            assert all("/ar/" not in url and "moh.gov.sa" not in url for url in urls)

        # Case 4: Non-Arabic non-English answer (French) -> returns ONLY English sources, never Arabic
        with patch("backend.generator.translate_to_english_medical_query", return_value="anemia"), \
             patch("backend.api.metadata_aware_retrieve", return_value=[mock_chunk]), \
             patch("backend.api.rerank_evidence", return_value=[mock_chunk]), \
             patch("backend.api.generate_clinical_answer", return_value="La carence en fer provoque une anemie et affecte le diabete."):
            res_fr = client.post("/api/chat", json={"message": "Quelles sont les causes de l'anemie ?"})
            assert res_fr.status_code == 200
            body_fr = res_fr.json()
            fr_urls = [s["url"] for s in body_fr["sources"]]
            assert fr_urls[0] == "https://www.who.int/publications/i/item/9789241513067"
            assert all("/ar/" not in url and "moh.gov.sa" not in url for url in fr_urls)

        # Case 5: Arabic answer -> returns ONLY Arabic sources, excludes English WHO/MedlinePlus URLs
        with patch("backend.generator.translate_to_english_medical_query", return_value="hypertension"), \
             patch("backend.api.metadata_aware_retrieve", return_value=[mock_chunk]), \
             patch("backend.api.rerank_evidence", return_value=[mock_chunk]), \
             patch("backend.api.generate_clinical_answer", return_value="ارتفاع ضغط الدم يحتاج إلى متابعة طبية منتظمة وتقليل الملح."):
            res_ar = client.post("/api/chat", json={"message": "ما هي أعراض ارتفاع ضغط الدم؟"})
            assert res_ar.status_code == 200
            body_ar = res_ar.json()
            assert body_ar["sources"], "Arabic medical answer should return Arabic official links"
            assert all(
                "/ar/" in s["url"] or "moh.gov.sa" in s["url"] or "sfda.gov.sa" in s["url"]
                for s in body_ar["sources"]
            )
            assert "https://www.who.int/publications/i/item/9789241513067" not in [
                s["url"] for s in body_ar["sources"]
            ]
        # Case 6: Arabic migraine question with retrieved evidence whose answer mentions vision/eyes
        # must still cite Arabic migraine and NOT pull eye/blindness links, and with ZERO
        # retrieved evidence must return [] + no-verified-source notice honestly.
        with patch("backend.generator.translate_to_english_medical_query", return_value="migraine"), \
             patch("backend.api.metadata_aware_retrieve", return_value=[mock_chunk]), \
             patch("backend.api.rerank_evidence", return_value=[mock_chunk]), \
             patch("backend.api.search_verified_medical_web", return_value=[]), \
             patch("backend.api.generate_clinical_answer", return_value="الصداع النصفي قد يسبب تشوش الرؤية وحساسية العيون للضوء."):
            res_migraine_ar = client.post("/api/chat", json={"message": "ما هي أعراض الصداع النصفي وكيف أتعامل معه؟"})
            assert res_migraine_ar.status_code == 200
            migraine_urls = [s["url"] for s in res_migraine_ar.json()["sources"]]
            assert migraine_urls == [
                "https://www.mayoclinic.org/ar/diseases-conditions/migraine-headache/symptoms-causes/syc-20360201"
            ]
    finally:
        app.dependency_overrides.clear()


def test_answer_without_retrieval_returns_empty_sources_and_honest_notice():
    """When retrieval returns zero evidence, do NOT fabricate support from the static catalog."""
    from fastapi.testclient import TestClient
    from backend.api import app
    from backend.auth_middleware import UserIdentity, get_verified_user
    from backend.generator import FIXED_DISCLAIMER

    app.dependency_overrides[get_verified_user] = lambda: UserIdentity(
        user_id="test-user-2",
        email="tester2@nuvira.local",
        email_verified=True,
    )
    client = TestClient(app)
    try:
        with patch("backend.generator.translate_to_english_medical_query", return_value="high blood pressure"), \
             patch("backend.api.metadata_aware_retrieve", return_value=[]), \
             patch("backend.api.rerank_evidence", return_value=[]), \
             patch("backend.api.search_verified_medical_web", return_value=[]), \
             patch("backend.api.generate_clinical_answer", return_value="Blood pressure is influenced by salt, weight and activity."):
            res = client.post("/api/chat", json={"message": "What causes high blood pressure?"})
            assert res.status_code == 200
            body = res.json()
            assert body["sources"] == []
            assert "No verified trusted source" in body["answer"]
            assert body["answer"].endswith(FIXED_DISCLAIMER["en"])

        with patch("backend.generator.translate_to_english_medical_query", return_value="migraine"), \
             patch("backend.api.metadata_aware_retrieve", return_value=[]), \
             patch("backend.api.rerank_evidence", return_value=[]), \
             patch("backend.api.search_verified_medical_web", return_value=[]), \
             patch("backend.api.generate_clinical_answer", return_value="الصداع النصفي حالة شائعة قد تسبب ألمًا في الرأس."):
            res_ar = client.post("/api/chat", json={"message": "ما هي أعراض الصداع النصفي؟"})
            assert res_ar.status_code == 200
            body_ar = res_ar.json()
            assert body_ar["sources"] == []
            assert "لم أجد مصدرًا موثوقًا" in body_ar["answer"]
            assert body_ar["answer"].endswith(FIXED_DISCLAIMER["ar"])
    finally:
        app.dependency_overrides.clear()


def test_emergency_first_includes_geo_number_and_fixed_disclaimer():
    """Emergency path runs before retrieval/model and includes geo local number + fixed disclaimer."""
    from fastapi.testclient import TestClient
    from backend.api import app
    from backend.auth_middleware import UserIdentity, get_verified_user
    from backend.generator import FIXED_DISCLAIMER

    app.dependency_overrides[get_verified_user] = lambda: UserIdentity(
        user_id="test-user-urgent",
        email="urgent@nuvira.local",
        email_verified=True,
    )
    client = TestClient(app)
    try:
        with patch("backend.api.retrieve_with_corpora") as mock_ret, \
             patch("backend.api.generate_clinical_answer") as mock_gen:
            res = client.post(
                "/api/chat",
                json={"message": "I am having severe chest pain and cannot breathe right now"},
                headers={"x-vercel-ip-country": "EG"},
            )
            assert res.status_code == 200
            body = res.json()
            assert body["risk_level"] == "urgent"
            assert body["response_type"] == "urgent"
            assert body["sources"] == []
            assert "123" in body["answer"]
            assert body["answer"].endswith(FIXED_DISCLAIMER["en"])
            mock_ret.assert_not_called()
            mock_gen.assert_not_called()
    finally:
        app.dependency_overrides.clear()


def test_system_prompt_contains_no_doctor_or_diagnosis_claims():
    from backend.prompts import SYSTEM_PROMPT

    assert "كطبيب" not in SYSTEM_PROMPT
    assert "لست طبيباً" in SYSTEM_PROMPT


def test_external_sources_allowlist_and_xml_parsing():
    class FakeResponse:
        def __init__(self, text="", json_data=None):
            self.text = text
            self._json = json_data or {}

        def raise_for_status(self):
            return None

        def json(self):
            return self._json

    xml_payload = """<?xml version="1.0" encoding="UTF-8"?>
    <nlmSearchResult>
      <list>
        <document url="http://medlineplus.gov/insecure.html">
          <content name="title">Insecure</content>
          <content name="FullSummary">Should be rejected.</content>
        </document>
        <document url="https://evil.example.com/fake">
          <content name="title">Evil</content>
          <content name="FullSummary">Should be rejected.</content>
        </document>
        <document url="https://medlineplus.gov/headache.html">
          <content name="title">&lt;span class="qt0"&gt;Headache&lt;/span&gt;</content>
          <content name="FullSummary">&lt;p&gt;Most headaches are tension headaches.&lt;/p&gt;</content>
        </document>
      </list>
    </nlmSearchResult>
    """
    pubmed_search = {"esearchresult": {"idlist": ["12345678"]}}
    pubmed_summary = {
        "result": {
            "uids": ["12345678"],
            "12345678": {
                "title": "Headache management review.",
                "fulljournalname": "New England Journal of Medicine",
                "pubdate": "2025 Jan",
            },
        }
    }

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, url, params=None):
            if "wsearch.nlm.nih.gov" in url:
                return FakeResponse(text=xml_payload)
            if "esearch.fcgi" in url:
                return FakeResponse(json_data=pubmed_search)
            if "esummary.fcgi" in url:
                return FakeResponse(json_data=pubmed_summary)
            raise AssertionError(f"Unexpected URL: {url}")

    with patch("backend.external_sources.httpx.Client", FakeClient):
        results = search_verified_medical_web("tension headache", max_results=4)

    assert len(results) == 2
    assert results[0]["metadata"]["url"] == "https://medlineplus.gov/headache.html"
    assert results[0]["metadata"]["title"] == "Headache"
    assert results[1]["metadata"]["url"] == "https://pubmed.ncbi.nlm.nih.gov/12345678/"
    assert "PubMed" in results[1]["metadata"]["publisher"]


def test_medlineplus_rejects_palliative_noise_and_ranks_title_match():
    class FakeResponse:
        def __init__(self, text="", json_data=None):
            self.text = text
            self._json = json_data or {}

        def raise_for_status(self):
            return None

        def json(self):
            return self._json

    xml_payload = """<?xml version="1.0" encoding="UTF-8"?>
    <nlmSearchResult>
      <list>
        <document url="https://medlineplus.gov/palliativecare.html">
          <content name="title">Palliative Care</content>
          <content name="FullSummary">Pain and symptom management for serious illness and migraine pain.</content>
        </document>
        <document url="https://medlineplus.gov/hospicecare.html">
          <content name="title">Hospice Care</content>
          <content name="FullSummary">End-of-life symptom management.</content>
        </document>
        <document url="https://medlineplus.gov/chroniclymphocyticleukemia.html">
          <content name="title">Chronic Lymphocytic Leukemia</content>
          <content name="FullSummary">Includes migraine and pain mentions.</content>
        </document>
        <document url="https://medlineplus.gov/genetictesting.html">
          <content name="title">Genetic Testing</content>
          <content name="FullSummary">Testing for conditions such as migraine.</content>
        </document>
        <document url="https://medlineplus.gov/migraine.html">
          <content name="title">Migraine</content>
          <content name="FullSummary">Migraine is a neurological condition causing throbbing headache.</content>
        </document>
      </list>
    </nlmSearchResult>
    """
    captured_terms = []

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, url, params=None):
            if "wsearch.nlm.nih.gov" in url:
                captured_terms.append(params.get("term"))
                return FakeResponse(text=xml_payload)
            if "esearch.fcgi" in url:
                return FakeResponse(json_data={"esearchresult": {"idlist": []}})
            raise AssertionError(f"Unexpected URL: {url}")

    with patch("backend.external_sources.httpx.Client", FakeClient):
        results = search_verified_medical_web("What are the symptoms and management of migraine?", max_results=4)

    assert captured_terms == ["migraine"]
    assert [r["metadata"]["url"] for r in results] == ["https://medlineplus.gov/migraine.html"]


def test_grounding_counts_any_language_while_display_prefers_arabic():
    from backend.sources_catalog import select_sources_with_grounding
    from backend.arabic_sources import catalog_sources as ar_catalog
    from backend.english_sources import catalog_sources as en_catalog

    en_retrieved = [
        {
            "title": "High blood pressure",
            "publisher": "World Health Organization (WHO)",
            "url": "https://www.who.int/news-room/fact-sheets/detail/hypertension",
        }
    ]

    # Case 1: Arabic answer with English retrieved chunk + matching Arabic topic ->
    # grounding counts from English retrieval, displayed links stay Arabic.
    res_matched = select_sources_with_grounding(
        answer_is_arabic=True,
        topic_text="ما هي أعراض ارتفاع ضغط الدم؟",
        retrieved_sources=en_retrieved,
        catalog_sources_fn=ar_catalog,
        english_catalog_sources_fn=en_catalog,
        max_items=5,
    )
    assert res_matched["has_retrieved_grounding"] is True
    assert res_matched["retrieved_languages"] == ["non_ar"]
    assert res_matched["sources"]
    assert all(
        "/ar/" in s["url"] or "moh.gov.sa" in s["url"]
        for s in res_matched["sources"]
    )

    # Case 2: Arabic answer with English retrieved chunk and NO matching Arabic catalog ->
    # falls back to displaying the retrieved English link (labelled).
    res_fallback = select_sources_with_grounding(
        answer_is_arabic=True,
        topic_text="سؤال نادر غير موجود في الفهرس",
        retrieved_sources=en_retrieved,
        catalog_sources_fn=ar_catalog,
        english_catalog_sources_fn=en_catalog,
        max_items=5,
    )
    assert res_fallback["has_retrieved_grounding"] is True
    assert len(res_fallback["sources"]) == 1
    assert res_fallback["sources"][0]["url"] == "https://www.who.int/news-room/fact-sheets/detail/hypertension"
    assert "English" in res_fallback["sources"][0]["publisher"]
