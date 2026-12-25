"""RAG isolation: a chunk marked private must not reach another user.

This is an integration test: it needs the embedding model. Run it with
RUN_INTEGRATION=1.
"""

import os
import sys

os.environ.setdefault(
    "HF_HOME",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".hf_cache"),
)
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pytest

from backend.retriever import FaissRetriever, RetrieverSettings
from backend.rag.index_store import FaissIndex

pytestmark = pytest.mark.integration


def test_rag_isolation():
    from fastembed import TextEmbedding

    from backend import config

    retriever = FaissRetriever(
        RetrieverSettings(
            embedding_model_name=config.EMBEDDING_MODEL_NAME,
            index_dir=os.path.join(config.PROCESSED_DATA_DIR, "my_rag"),
            max_chunks=8,
        )
    )

    test_docs = [
        {"text": "This is a secret document for User A", "metadata": {"owner_id": "user_a", "visibility": "private"}},
        {"text": "This is a secret document for User B", "metadata": {"owner_id": "user_b", "visibility": "private"}},
        {"text": "This is a shared document for A and B", "metadata": {"allowed_user_ids": ["user_a", "user_b"], "visibility": "private"}},
        {"text": "This is a public clinical document", "metadata": {"visibility": "public"}},
        {"text": "This is a private document with no owner (fail-closed test)", "metadata": {"visibility": "private"}},
    ]

    embedder = TextEmbedding(model_name=config.EMBEDDING_MODEL_NAME, threads=1)
    vectors = list(embedder.embed([d["text"] for d in test_docs]))
    retriever._embedder = embedder
    retriever.index = FaissIndex.build(vectors, test_docs)

    result = retriever.retrieve("secret document for User A", authorized_user_id="user_a")
    assert any("User A" in d["text"] for d in result), "User A should see their own doc"

    result = retriever.retrieve("secret document for User A", authorized_user_id="user_b")
    assert not any("User A" in d["text"] for d in result), "User B must not see User A's doc"

    result = retriever.retrieve("shared document", authorized_user_id="user_a")
    assert any("shared document" in d["text"] for d in result), "User A should see the shared doc"

    result = retriever.retrieve("shared document", authorized_user_id="user_c")
    assert not any("shared document" in d["text"] for d in result), "User C must not see the shared doc"

    result = retriever.retrieve("public clinical document", authorized_user_id="user_any")
    assert any("public clinical document" in d["text"] for d in result), "public docs are visible"

    result = retriever.retrieve("private document with no owner", authorized_user_id="user_a")
    assert not any("private document with no owner" in d["text"] for d in result), "ownerless private docs fail closed"

    result = retriever.retrieve("secret document for User B", authorized_user_id="user_a")
    assert not any("User B" in d["text"] for d in result), "User A must not see User B's doc"
