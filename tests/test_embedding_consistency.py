import pytest
from backend.config import EMBEDDING_MODEL_NAME

def test_embedding_model_consistency():
    # Read ingest.py and retriever.py to make sure they use the same embedding model
    with open("ingest.py", "r", encoding="utf-8") as f:
        ingest_content = f.read()

    with open("backend/retriever.py", "r", encoding="utf-8") as f:
        retriever_content = f.read()

    assert EMBEDDING_MODEL_NAME in ingest_content or "EMBEDDING_MODEL_NAME" in ingest_content, \
        "ingest.py does not appear to use EMBEDDING_MODEL_NAME from backend.config"

    assert "EMBEDDING_MODEL_NAME" in retriever_content, \
        "backend/retriever.py does not appear to use EMBEDDING_MODEL_NAME from backend.config"
