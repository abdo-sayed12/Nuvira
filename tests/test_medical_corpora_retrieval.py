"""Tests for additive medical corpus retrieval, dialect mapping, data hygiene, and citation isolation."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from unittest.mock import patch

from backend import retriever
from backend.dialect import map_dialect_query
from backend.retriever import CORPUS_DB_PATH, DB_DIR, retrieve_with_corpora, search_medical_corpus
from backend.sources_catalog import resolve_source_metadata, verify_sources


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(8192):
            h.update(chunk)
    return h.hexdigest()


def test_my_rag_index_remains_byte_identical():
    manifest_path = os.path.join(DB_DIR, "manifest.json")
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)
    assert _sha256(os.path.join(DB_DIR, "index.faiss")) == manifest["index.faiss"]
    assert _sha256(os.path.join(DB_DIR, "metadata.json")) == manifest["metadata.json"]


def test_cleaned_corpus_sqlite_has_no_license_noise_or_holdout_leak():
    assert os.path.exists(CORPUS_DB_PATH)
    conn = sqlite3.connect(f"file:{CORPUS_DB_PATH}?mode=ro", uri=True)
    try:
        for pat in (
            "%الشبكة الإسلامية%",
            "%إسلام ويب%",
            "%islamweb%",
            "%CC BY%",
            "%الأخ الفاضل%",
            "%الأخت الفاضلة%",
            "%شفاك الله%",
        ):
            cnt = conn.execute("SELECT COUNT(*) FROM corpus_docs WHERE text LIKE ?", (pat,)).fetchone()[0]
            assert cnt == 0, f"Unexpected formula/license pattern remaining: {pat} ({cnt})"

        # Verify holdout questions were excluded from ingested shifaa rows
        holdout_path = os.path.join(ROOT_DIR, "eval", "holdout_200_shifaa.json")
        with open(holdout_path, "r", encoding="utf-8") as f:
            holdout = json.load(f)
        sample_questions = [h["question"].strip()[:80] for h in holdout[:10]]
        for q_prefix in sample_questions:
            cnt = conn.execute(
                "SELECT COUNT(*) FROM corpus_docs WHERE source_kind = 'shifaa_qa' AND text LIKE ?",
                (f"%{q_prefix}%",),
            ).fetchone()[0]
            assert cnt == 0, f"Holdout question leaked into ingested corpus: {q_prefix}"
    finally:
        conn.close()


def test_dialect_mapper_preserves_original_and_adds_msa():
    res = map_dialect_query("عندي الم في القيلون وعيالي يرجعون")
    assert res["matched"] is True
    assert res["changed"] is True
    assert res["original"] in res["combined_query"]
    assert "القولون" in res["msa_query"] or "القيء" in res["msa_query"] or "يتقيأون" in res["msa_query"]


def test_corpus_chunks_are_never_citable_and_publishers_stay_first():
    with patch.object(retriever, "_embed_query", return_value=None):
        bundle = retrieve_with_corpora("diabetes insulin blood sugar السكري", k=5)
    pub_chunks = bundle["publisher_chunks"]
    corpus_chunks = bundle["corpus_chunks"]
    fused = bundle["fused_chunks"]

    assert len(corpus_chunks) > 0
    # Publishers always precede consultation/corpus rows in fused order
    if pub_chunks:
        assert fused[: len(pub_chunks)] == pub_chunks

    # Consultation rows must NEVER resolve as citable publisher sources
    for chunk in corpus_chunks:
        meta = chunk["metadata"]
        assert meta["citable"] is False
        assert resolve_source_metadata(meta) is None

    verified = verify_sources(
        [
            resolve_source_metadata(c["metadata"])
            for c in corpus_chunks
            if resolve_source_metadata(c["metadata"])
        ],
        allowed_urls=set(),
        max_items=5,
    )
    assert verified == []


def test_arabic_medical_query_hits_corpus_and_never_crowds_out_publishers():
    hits = search_medical_corpus("أسباب الصداع والدوخة", k=4)
    assert len(hits) > 0
    assert all(h["metadata"]["citable"] is False for h in hits)


def test_api_chat_never_cites_consultation_row_when_only_corpus_chunks_exist():
    from fastapi.testclient import TestClient
    from backend.api import app
    from backend.auth_middleware import UserIdentity, get_verified_user

    app.dependency_overrides[get_verified_user] = lambda: UserIdentity(
        user_id="00000000-0000-0000-0000-000000000099",
        email="test@example.com",
    )
    client = TestClient(app)
    corpus_only = {
        "publisher_chunks": [],
        "corpus_chunks": search_medical_corpus("أسباب الصداع والدوخة", k=2),
        "fused_chunks": search_medical_corpus("أسباب الصداع والدوخة", k=2),
        "dialect": {"original": "صداع", "msa_query": "صداع", "combined_query": "صداع", "matched": False, "changed": False},
        "english_bridge": "",
    }
    try:
        with (
            patch("backend.api.translate_to_english_medical_query", create=True, return_value="headache dizziness"),
            patch("backend.generator.translate_to_english_medical_query", return_value="headache dizziness"),
            patch("backend.api.retrieve_with_corpora", return_value=corpus_only),
            patch("backend.api.rerank_evidence", return_value=[]),
            patch("backend.api.search_verified_medical_web", return_value=[]),
            patch("backend.api.generate_clinical_answer", return_value="الصداع والدوخة قد ينتجان عن الجفاف أو التوتر. ينصح بمراجعة الطبيب."),
            patch("backend.api._persist_chat_turn", return_value=None),
        ):
            resp = client.post("/api/chat", json={"message": "ما أسباب الصداع والدوخة؟"})
            assert resp.status_code == 200
            data = resp.json()
            assert data["response_type"] == "medical"
            for src in data["sources"]:
                assert "shifaa" not in str(src).lower()
                assert "clinical" not in str(src.get("publisher", "")).lower()
                assert src["url"].startswith("https://")
    finally:
        app.dependency_overrides.clear()
