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


def test_chat_endpoint_zero_retrieval_and_verified_sources(chat_endpoint):
    client, retriever, generator = chat_endpoint
    generator.search_query = "heel spur pain"
    generator.answer_text = "General safe guidance follows.\n\nSupporting References:\n- Fake"

    # Case 1: local and external retrieval return nothing -> an explicit notice
    # and no sources at all.
    with patch("backend.services.chat_service.search_verified_medical_web", return_value=[]):
        res_empty = client.post("/api/chat", json={"message": "What causes hiccups?"})
    assert res_empty.status_code == 200
    body = res_empty.json()
    assert body["sources"] == []
    assert "No verified trusted source" in body["answer"]
    assert "General safe guidance follows." in body["answer"]
    assert "Supporting References" not in body["answer"]

    # Case 2: an English answer cites the verified English pages it retrieved,
    # never an Arabic catalog link.
    ext_chunk = {
        "text": "Tension headaches are the most common type of headache.",
        "metadata": {
            "url": "https://medlineplus.gov/tensionheadache.html",
            "title": "Tension Headache",
            "publisher": "MedlinePlus (National Library of Medicine / NIH)",
        },
    }
    generator.search_query = "tension headache"
    generator.answer_text = "Tension headaches and diabetes advice in English."
    retriever.retrieved = [ext_chunk]
    retriever.reranked = [ext_chunk]
    with patch("backend.services.chat_service.search_verified_medical_web", return_value=[ext_chunk]):
        res_ext = client.post(
            "/api/chat", json={"message": "What causes tension headache and diabetes?"}
        )
    assert res_ext.status_code == 200
    body_ext = res_ext.json()
    ext_urls = [s["url"] for s in body_ext["sources"]]
    assert ext_urls[0] == "https://medlineplus.gov/tensionheadache.html"


def test_english_answer_without_retrieval_cites_english_catalog(chat_endpoint):
    """An English answer must never be left without citations."""
    client, retriever, generator = chat_endpoint
    generator.search_query = "high blood pressure"
    generator.answer_text = "Blood pressure is influenced by salt, weight and activity."

    with patch("backend.services.chat_service.search_verified_medical_web", return_value=[]):
        res = client.post("/api/chat", json={"message": "What causes high blood pressure?"})

    assert res.status_code == 200
    urls = [s["url"] for s in res.json()["sources"]]
    assert urls, "English medical answer should return English official links"
    assert any(
        "who.int" in u or "medlineplus.gov" in u or "nhs.uk" in u or "mayoclinic.org" in u
        for u in urls
    )
    assert all("/ar/" not in u and "moh.gov.sa" not in u for u in urls)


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
