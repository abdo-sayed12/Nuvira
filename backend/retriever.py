"""FAISS retrieval and reranking.

Importing this module is cheap: the embedding model, the FAISS index and the
reranker are loaded by load_retriever(), which the application calls once at
startup. That keeps imports free of downloads and lets tests replace
`vectorstore` without loading a model.
"""

from __future__ import annotations

import os
import re
import threading
from typing import Optional

from backend import config

vectorstore = None
tokenizer_rerank = None
model_rerank = None
load_error: Optional[str] = None

DB_DIR = os.path.join(config.PROCESSED_DATA_DIR, "my_rag")

_lock = threading.Lock()


def load_retriever(force: bool = False) -> bool:
    """Load the index and the reranker. Returns True when the index is usable."""
    global vectorstore, tokenizer_rerank, model_rerank, load_error

    with _lock:
        if not force and vectorstore is not None and model_rerank is not None:
            return True

        from langchain_community.embeddings import HuggingFaceEmbeddings
        from langchain_community.vectorstores import FAISS
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        print(f"DB_DIR: {DB_DIR}")
        embeddings = HuggingFaceEmbeddings(model_name=config.EMBEDDING_MODEL_NAME)

        index_file = os.path.join(DB_DIR, "index.faiss")
        if os.path.exists(index_file):
            vectorstore = FAISS.load_local(
                DB_DIR, embeddings, allow_dangerous_deserialization=True
            )
            print("Loaded vectorstore")
        else:
            vectorstore = None
            print("No index.faiss found")

        tokenizer_rerank = AutoTokenizer.from_pretrained(config.RERANKER_MODEL_NAME)
        model_rerank = AutoModelForSequenceClassification.from_pretrained(
            config.RERANKER_MODEL_NAME
        )
        model_rerank.eval()
        load_error = None
        return vectorstore is not None


def _ensure_reranker() -> None:
    if tokenizer_rerank is None or model_rerank is None:
        load_retriever()
    if tokenizer_rerank is None or model_rerank is None:
        raise RuntimeError("The reranker is not loaded")


def extract_condition_from_query(query: str) -> str:
    query_lower = query.lower()
    for condition in config.CONDITION_MAP.keys():
        if condition in query_lower:
            return condition
    return None


def metadata_aware_retrieve(
    query: str, k: int = config.AI_MAX_RETRIEVAL_CHUNKS, authorized_user_id: str | None = None
):
    if not isinstance(query, str) or not query.strip():
        return []
    k = max(1, min(int(k), config.AI_MAX_RETRIEVAL_CHUNKS))

    if vectorstore is None:
        return []

    docs = vectorstore.similarity_search(query, k=k)

    retrieved_chunks = []
    for doc in docs:
        metadata = doc.metadata if isinstance(doc.metadata, dict) else {}
        owner_id = metadata.get("owner_id")
        allowed_users = metadata.get("allowed_user_ids")
        if owner_id and str(owner_id) != str(authorized_user_id):
            continue
        if allowed_users is not None:
            if not isinstance(allowed_users, (list, tuple, set)) or str(
                authorized_user_id
            ) not in {str(value) for value in allowed_users}:
                continue
        if metadata.get("visibility") == "private" and not owner_id and allowed_users is None:
            continue
        text_content = str(doc.page_content)[: config.AI_MAX_CONTEXT_CHARS]

        if not metadata.get("section_number") or not metadata.get("section_name"):
            # Match formats like "36   Prevention of cardiovascular disease"
            match = re.match(r"^(\d+[\.\d]*)\s+([^\n]{3,60})\n", text_content)
            if match:
                if not metadata.get("section_number"):
                    metadata["section_number"] = match.group(1)
                if not metadata.get("section_name"):
                    metadata["section_name"] = match.group(2).strip()
            else:
                first_line = text_content.split("\n")[0].strip()
                if len(first_line) < 100 and not metadata.get("section_name"):
                    metadata["section_name"] = first_line

        retrieved_chunks.append({"text": text_content, "metadata": metadata})

    condition = extract_condition_from_query(query)
    if not condition:
        print("No condition found")
        return retrieved_chunks

    section_num = config.CONDITION_MAP[condition]
    filtered_chunks = []

    for chunk in retrieved_chunks:
        chunk_section = chunk.get("metadata", {}).get("section_number")
        if not chunk_section:
            filtered_chunks.append(chunk)
        elif str(chunk_section).startswith(section_num) or "general" in str(
            chunk_section
        ).lower():
            filtered_chunks.append(chunk)

    print(f"Filtered chunks: {len(filtered_chunks)}")
    return filtered_chunks


def rerank_evidence(query: str, retrieved_chunks: list, top_k: int = 3):
    if not retrieved_chunks:
        return []

    _ensure_reranker()

    import torch

    top_k = max(1, min(int(top_k), 5))
    retrieved_chunks = retrieved_chunks[: config.AI_MAX_RETRIEVAL_CHUNKS]
    pairs = [
        [query[:10000], str(chunk.get("text", ""))[:100000]] for chunk in retrieved_chunks
    ]
    inputs = tokenizer_rerank(
        pairs, padding=True, truncation=True, return_tensors="pt", max_length=512
    )

    with torch.no_grad():
        scores = model_rerank(**inputs).logits.view(-1).float()

    ranked_indices = torch.argsort(scores, descending=True).tolist()
    reranked_chunks = [retrieved_chunks[i] for i in ranked_indices[:top_k]]
    print(f"Reranked chunks: {len(reranked_chunks)}")
    return reranked_chunks
