import os
import json
import hashlib
import faiss
import httpx
import numpy as np
from rank_bm25 import BM25Okapi
from backend.config import (
    AI_MAX_RETRIEVAL_CHUNKS,
    AI_MAX_CONTEXT_CHARS,
    EMBEDDING_MODEL_NAME,
    PROCESSED_DATA_DIR,
    RERANKER_MODEL_NAME,
)

DB_DIR = os.path.join(PROCESSED_DATA_DIR, "my_rag")
CF_AI_WORKER_URL = os.getenv("CF_AI_WORKER_URL", "").strip().rstrip("/")
CF_AI_WORKER_SECRET = os.getenv("CF_AI_WORKER_SECRET", "").strip()


def compute_sha256(filepath):
    if not os.path.exists(filepath):
        return None
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(8192):
            h.update(chunk)
    return h.hexdigest()


def verify_manifest():
    manifest_path = os.path.join(DB_DIR, "manifest.json")
    if not os.path.exists(manifest_path):
        return False
    try:
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest = json.load(f)

        faiss_path = os.path.join(DB_DIR, "index.faiss")
        meta_path = os.path.join(DB_DIR, "metadata.json")

        if compute_sha256(faiss_path) != manifest.get("index.faiss"):
            print("CRITICAL: FAISS index SHA-256 mismatch!")
            return False
        if compute_sha256(meta_path) != manifest.get("metadata.json"):
            print("CRITICAL: metadata.json SHA-256 mismatch!")
            return False
        return True
    except Exception as e:
        print(f"Manifest check error: {e}")
        return False


faiss_index = None
metadata_store = []
bm25_index = None

if verify_manifest():
    print("[OK] Manifest SHA-256 verified. Loading vectorstore & metadata safely...")
    faiss_index = faiss.read_index(os.path.join(DB_DIR, "index.faiss"))
    with open(os.path.join(DB_DIR, "metadata.json"), "r", encoding="utf-8") as f:
        metadata_store = json.load(f)

    corpus_tokens = [item["text"].lower().split() for item in metadata_store]
    bm25_index = BM25Okapi(corpus_tokens)
else:
    print("[WARN] Safe vectorstore load skipped: missing or corrupt manifest.")


_local_embeddings = None
_local_tokenizer_rerank = None
_local_model_rerank = None


def _get_local_embeddings():
    global _local_embeddings
    if _local_embeddings is None:
        from langchain_community.embeddings import HuggingFaceEmbeddings
        _local_embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL_NAME)
    return _local_embeddings


def _get_local_reranker():
    global _local_tokenizer_rerank, _local_model_rerank
    if _local_model_rerank is None:
        import torch
        from transformers import AutoTokenizer, AutoModelForSequenceClassification
        _local_tokenizer_rerank = AutoTokenizer.from_pretrained(RERANKER_MODEL_NAME)
        _local_model_rerank = AutoModelForSequenceClassification.from_pretrained(RERANKER_MODEL_NAME)
        _local_model_rerank.eval()
    return _local_tokenizer_rerank, _local_model_rerank


def _embed_query(query: str) -> np.ndarray | None:
    """Embed a query using the configured remote Cloudflare AI Worker or local model."""
    if CF_AI_WORKER_URL:
        try:
            headers = {"Content-Type": "application/json"}
            if CF_AI_WORKER_SECRET:
                headers["Authorization"] = f"Bearer {CF_AI_WORKER_SECRET}"
            resp = httpx.post(
                f"{CF_AI_WORKER_URL}/embed",
                json={"text": query[:4000]},
                headers=headers,
                timeout=8.0,
            )
            resp.raise_for_status()
            vec = np.array(resp.json()["vector"], dtype="float32")
            norm = float(np.linalg.norm(vec))
            if norm > 0:
                vec = vec / norm
            return vec
        except Exception as e:
            print(f"[WARN] Remote embedding failed, falling back to BM25: {e}")
            return None

    local_emb = _get_local_embeddings()
    return np.array(local_emb.embed_query(query), dtype="float32")


def reciprocal_rank_fusion(dense_ranks: list, lex_ranks: list, k: int = 60) -> list:
    """RRF Fusion algorithm combining Dense and BM25 search rankings."""
    rrf_score = {}

    for rank, doc_id in enumerate(dense_ranks):
        if doc_id < 0:
            continue
        rrf_score[doc_id] = rrf_score.get(doc_id, 0.0) + 1.0 / (k + rank + 1)

    for rank, doc_id in enumerate(lex_ranks):
        if doc_id < 0:
            continue
        rrf_score[doc_id] = rrf_score.get(doc_id, 0.0) + 1.0 / (k + rank + 1)

    sorted_docs = sorted(rrf_score.items(), key=lambda item: item[1], reverse=True)
    return [doc_id for doc_id, _score in sorted_docs]


def hybrid_retrieve(query: str, k: int = AI_MAX_RETRIEVAL_CHUNKS, authorized_user_id: str | None = None) -> list:
    """Hybrid Retrieval (Dense FAISS + Lexical BM25 with RRF)."""
    if not isinstance(query, str) or not query.strip() or faiss_index is None or bm25_index is None:
        return []

    dense_ids: list[int] = []
    query_vector = _embed_query(query)
    if query_vector is not None:
        _, indices = faiss_index.search(np.array([query_vector], dtype="float32"), k * 2)
        dense_ids = indices[0].tolist()

    query_tokens = query.lower().split()
    lex_scores = bm25_index.get_scores(query_tokens)
    lex_ids = np.argsort(lex_scores)[::-1][: k * 2].tolist()

    fused_ids = reciprocal_rank_fusion(dense_ids, lex_ids)

    retrieved_chunks = []
    for doc_id in fused_ids[:k]:
        if 0 <= doc_id < len(metadata_store):
            item = metadata_store[doc_id]
            metadata = item.get("metadata", {})

            owner_id = metadata.get("owner_id")
            if owner_id and str(owner_id) != str(authorized_user_id):
                continue

            retrieved_chunks.append({
                "text": item["text"][:AI_MAX_CONTEXT_CHARS],
                "metadata": metadata,
            })

    return retrieved_chunks


def metadata_aware_retrieve(query: str, k: int = AI_MAX_RETRIEVAL_CHUNKS, authorized_user_id: str | None = None):
    """Wrapper for backward compatibility."""
    return hybrid_retrieve(query, k, authorized_user_id)


def rerank_evidence(query: str, retrieved_chunks: list, top_k: int = 3) -> list:
    if not retrieved_chunks:
        return []

    top_k = max(1, min(int(top_k), 5))
    retrieved_chunks = retrieved_chunks[:AI_MAX_RETRIEVAL_CHUNKS]

    if CF_AI_WORKER_URL:
        try:
            headers = {"Content-Type": "application/json"}
            if CF_AI_WORKER_SECRET:
                headers["Authorization"] = f"Bearer {CF_AI_WORKER_SECRET}"
            resp = httpx.post(
                f"{CF_AI_WORKER_URL}/rerank",
                json={
                    "query": query[:2000],
                    "contexts": [{"text": str(c.get("text", ""))[:4000]} for c in retrieved_chunks],
                },
                headers=headers,
                timeout=8.0,
            )
            resp.raise_for_status()
            ranked = sorted(resp.json().get("response", []), key=lambda x: x.get("score", 0), reverse=True)
            indices = [int(item["id"]) for item in ranked if 0 <= int(item.get("id", -1)) < len(retrieved_chunks)]
            if indices:
                return [retrieved_chunks[i] for i in indices[:top_k]]
        except Exception as e:
            print(f"[WARN] Remote rerank failed, keeping RRF order: {e}")
        return retrieved_chunks[:top_k]

    import torch
    tokenizer_rerank, model_rerank = _get_local_reranker()
    pairs = [[query[:10000], str(chunk.get("text", ""))[:100000]] for chunk in retrieved_chunks]
    inputs = tokenizer_rerank(pairs, padding=True, truncation=True, return_tensors="pt", max_length=512)

    with torch.no_grad():
        scores = model_rerank(**inputs).logits.view(-1).float()

    ranked_indices = torch.argsort(scores, descending=True).tolist()
    return [retrieved_chunks[i] for i in ranked_indices[:top_k]]
