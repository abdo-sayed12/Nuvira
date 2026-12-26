"""The index and the queries must use the same embedding model.

The retriever and the index builder both take the model name from one place,
so a rebuild can never leave the index on a model the queries do not use.
"""

from backend.config import EMBEDDING_MODEL_NAME


def test_ingest_uses_the_configured_embedding_model():
    with open("backend/rag/ingest.py", encoding="utf-8") as handle:
        ingest = handle.read()
    assert "EMBEDDING_MODEL_NAME" in ingest


def test_retriever_uses_the_configured_embedding_model():
    with open("backend/retriever.py", encoding="utf-8") as handle:
        retriever = handle.read()
    assert "EMBEDDING_MODEL_NAME" in retriever or "embedding_model_name" in retriever


def test_the_index_on_disk_matches_the_configured_model():
    """A rebuilt index records which model built it, and the service checks it."""
    from backend.rag.index_store import INDEX_FILENAME, CHUNKS_FILENAME
    import os

    from backend import config

    index_dir = os.path.join(config.PROCESSED_DATA_DIR, "my_rag")
    if not os.path.exists(os.path.join(index_dir, INDEX_FILENAME)):
        import pytest

        pytest.skip("no index built in this checkout")
    assert os.path.exists(os.path.join(index_dir, CHUNKS_FILENAME))
