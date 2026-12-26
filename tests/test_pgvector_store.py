"""Tests for Supabase pgvector store and citable=False protection."""

from __future__ import annotations

import os
import sys
from unittest.mock import patch

import numpy as np

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from backend.pgvector_store import format_vector_literal, pgvector_search
from backend.sources_catalog import resolve_source_metadata


def test_format_vector_literal_formats_1024_dims():
    vec = np.ones(1024, dtype="float32") * 0.25
    lit = format_vector_literal(vec)
    assert lit.startswith("[0.250000,")
    assert lit.endswith("]")
    assert len(lit.split(",")) == 1024


def test_pgvector_search_parses_rpc_rows_and_preserves_citable_flag():
    class FakeResp:
        def raise_for_status(self):
            return None

        def json(self):
            return [
                {
                    "id": 1,
                    "source_key": "statpearls",
                    "external_id": "sp:1",
                    "title": "Hypertension",
                    "publisher": "StatPearls (NCBI)",
                    "url": "https://www.ncbi.nlm.nih.gov/books/NBK482189/",
                    "language": "en",
                    "citable": False,
                    "content": "Clinical overview text.",
                    "metadata": {"section": "Introduction"},
                    "similarity": 0.91,
                },
                {
                    "id": 2,
                    "source_key": "my_rag",
                    "external_id": "my_rag:1",
                    "title": "Prevention of cardiovascular disease",
                    "publisher": "World Health Organization (WHO)",
                    "url": "https://www.who.int/publications/i/item/9789241547178",
                    "language": "en",
                    "citable": True,
                    "content": "WHO guidance excerpt.",
                    "metadata": {"page": 1},
                    "similarity": 0.88,
                },
            ]

    vec = np.zeros(1024, dtype="float32")
    with (
        patch.dict(os.environ, {"SUPABASE_URL": "https://example.supabase.co", "SUPABASE_ANON_KEY": "anon"}),
        patch("backend.pgvector_store.httpx.post", return_value=FakeResp()) as mock_post,
    ):
        chunks = pgvector_search(vec, k=5, min_similarity=0.575)

    assert mock_post.called
    assert len(chunks) == 2
    assert chunks[0]["metadata"]["citable"] is False
    assert chunks[1]["metadata"]["citable"] is True

    # Non-citable pgvector rows must NEVER resolve as user-facing citations
    assert resolve_source_metadata(chunks[0]["metadata"]) is None
    assert resolve_source_metadata(chunks[1]["metadata"]) == {
        "title": "Prevention of cardiovascular disease",
        "publisher": "World Health Organization (WHO)",
        "url": "https://www.who.int/publications/i/item/9789241547178",
    }
