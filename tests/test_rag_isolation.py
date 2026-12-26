"""Tests for per-user metadata/owner isolation and verified-source enforcement in retrieval."""

import os
import sys
from unittest.mock import patch

import faiss
import numpy as np
from rank_bm25 import BM25Okapi

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend import retriever


def test_rag_owner_isolation_and_citable_filtering():
    """Verify hybrid_retrieve enforces owner_id isolation and skips non-citable or unverified rows."""
    docs = [
        {
            "text": "Private cardiac note for user alpha insulin dosage record",
            "metadata": {
                "owner_id": "user_alpha",
                "url": "https://www.who.int/publications/i/item/9789241547178",
                "title": "WHO CVD",
                "publisher": "WHO",
            },
        },
        {
            "text": "Private cardiac note for user beta insulin dosage record",
            "metadata": {
                "owner_id": "user_beta",
                "url": "https://www.who.int/publications/i/item/9789241547178",
                "title": "WHO CVD",
                "publisher": "WHO",
            },
        },
        {
            "text": "Public insulin guideline diabetes nutrition note",
            "metadata": {
                "url": "https://www.who.int/publications/i/item/9789241513067",
                "title": "WHO Anaemia",
                "publisher": "WHO",
            },
        },
        {
            "text": "Non-citable internal corpus row about insulin diabetes",
            "metadata": {
                "citable": False,
                "url": "https://www.who.int/publications/i/item/9789241513067",
            },
        },
    ]

    # Deterministic 4-D vectors for unit testing FAISS + BM25 isolation
    vectors = np.array(
        [
            [1.0, 0.0, 0.0, 0.0],
            [0.99, 0.1, 0.0, 0.0],
            [0.98, 0.2, 0.0, 0.0],
            [0.97, 0.3, 0.0, 0.0],
        ],
        dtype="float32",
    )
    index = faiss.IndexFlatL2(4)
    index.add(vectors)
    bm25 = BM25Okapi([d["text"].lower().split() for d in docs])

    with patch.object(retriever, "faiss_index", index), \
         patch.object(retriever, "bm25_index", bm25), \
         patch.object(retriever, "metadata_store", docs), \
         patch.object(retriever, "_embed_query", return_value=vectors[0]):
        res_alpha = retriever.metadata_aware_retrieve("cardiac insulin", k=5, authorized_user_id="user_alpha")
        texts_alpha = [r["text"] for r in res_alpha]
        assert any("user alpha" in t for t in texts_alpha)
        assert not any("user beta" in t for t in texts_alpha)
        assert any("Public insulin guideline" in t for t in texts_alpha)
        assert not any("Non-citable" in t for t in texts_alpha)

        res_anon = retriever.metadata_aware_retrieve("cardiac insulin", k=5, authorized_user_id=None)
        texts_anon = [r["text"] for r in res_anon]
        assert not any("user alpha" in t or "user beta" in t for t in texts_anon)
        assert any("Public insulin guideline" in t for t in texts_anon)
