import os
import re
import json
import hashlib
import sqlite3
import unicodedata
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
from backend.dialect import map_dialect_query
from backend.pgvector_store import is_pgvector_enabled, pgvector_search
from backend.sources_catalog import resolve_source_metadata

DB_DIR = os.path.join(PROCESSED_DATA_DIR, "my_rag")
CF_AI_WORKER_URL = os.getenv("CF_AI_WORKER_URL", "").strip().rstrip("/")
CF_AI_WORKER_SECRET = os.getenv("CF_AI_WORKER_SECRET", "").strip()

# L2 squared distance ceiling for normalized BGE vectors (2 * (1 - cosine_sim)).
# 0.85 corresponds to cosine similarity >= 0.575, keeping relevant PDF excerpts.
MAX_FAISS_L2_DIST = 0.85
MIN_BM25_SCORE = 4.0
MIN_RERANK_SCORE = 0.15
MIN_LEX_ONLY_RERANK_SCORE = 0.65

_QUERY_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "before", "after", "by",
    "can", "could", "did", "do", "does", "done", "for", "from", "give", "had",
    "has", "have", "he", "her", "his", "how", "i", "if", "in", "into", "is",
    "it", "its", "just", "like", "may", "me", "might", "more", "most", "much",
    "must", "my", "no", "not", "now", "of", "on", "one", "only", "or", "other",
    "our", "out", "over", "said", "see", "she", "should", "since", "so", "some",
    "such", "take", "than", "that", "the", "their", "them", "then", "there",
    "these", "they", "this", "those", "through", "time", "to", "too", "under",
    "until", "up", "use", "used", "using", "very", "wait", "was", "we", "were",
    "what", "when", "where", "which", "while", "who", "why", "will", "with",
    "without", "would", "you", "your", "day", "days", "week", "weeks", "month",
    "months", "year", "years",
    "about", "causes", "cause", "symptoms", "symptom", "treatment", "relief",
    "manage", "mild", "general", "tell", "explain", "help",
}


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

    try:
        local_emb = _get_local_embeddings()
        return np.array(local_emb.embed_query(query), dtype="float32")
    except Exception as e:
        print(f"[WARN] Local embedding unavailable, falling back to BM25: {e}")
        return None


def _extract_bm25_tokens(query: str) -> list[str]:
    words = re.findall(r"[A-Za-z0-9\u0600-\u06FF]+", query.lower())
    return [w for w in words if len(w) > 2 and w not in _QUERY_STOPWORDS]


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


def pgvector_retrieve(
    query: str,
    k: int = AI_MAX_RETRIEVAL_CHUNKS,
    *,
    source_keys: list[str] | None = None,
    citable: bool | None = None,
    min_similarity: float = 0.575,
) -> list[dict]:
    """Query Supabase pgvector via _embed_query + match_medical_chunks RPC."""
    if not isinstance(query, str) or not query.strip() or not is_pgvector_enabled():
        return []
    query_vector = _embed_query(query)
    if query_vector is None:
        return []
    rows = pgvector_search(
        query_vector,
        k=k,
        min_similarity=min_similarity,
        source_keys=source_keys,
        citable=citable,
    )
    return rows or []


def hybrid_retrieve(query: str, k: int = AI_MAX_RETRIEVAL_CHUNKS, authorized_user_id: str | None = None) -> list:
    """Hybrid Retrieval (Dense FAISS + Lexical BM25 with RRF) returning only verified-source relevant chunks."""
    if not isinstance(query, str) or not query.strip() or faiss_index is None or bm25_index is None:
        return []

    k = max(1, min(int(k), AI_MAX_RETRIEVAL_CHUNKS))
    dense_ids: list[int] = []
    query_vector = _embed_query(query)
    if query_vector is not None:
        distances, indices = faiss_index.search(np.array([query_vector], dtype="float32"), k * 2)
        for dist, doc_id in zip(distances[0].tolist(), indices[0].tolist()):
            if doc_id >= 0 and dist <= MAX_FAISS_L2_DIST:
                dense_ids.append(doc_id)

    query_tokens = _extract_bm25_tokens(query)
    lex_ids: list[int] = []
    if query_tokens:
        lex_scores = bm25_index.get_scores(query_tokens)
        top_lex = np.argsort(lex_scores)[::-1][: k * 2].tolist()
        lex_ids = [idx for idx in top_lex if float(lex_scores[idx]) >= MIN_BM25_SCORE]

    if not dense_ids and not lex_ids:
        return []

    fused_ids = reciprocal_rank_fusion(dense_ids, lex_ids)

    retrieved_chunks = []
    for doc_id in fused_ids:
        if 0 <= doc_id < len(metadata_store):
            item = metadata_store[doc_id]
            metadata = dict(item.get("metadata", {}) or {})

            owner_id = metadata.get("owner_id")
            if owner_id and str(owner_id) != str(authorized_user_id):
                continue

            resolved = resolve_source_metadata(metadata)
            if resolved is None:
                continue

            metadata.update(resolved)
            metadata["_from_dense"] = doc_id in dense_ids
            retrieved_chunks.append({
                "text": item["text"][:AI_MAX_CONTEXT_CHARS],
                "metadata": metadata,
            })
            if len(retrieved_chunks) >= k:
                break

    return retrieved_chunks


def metadata_aware_retrieve(query: str, k: int = AI_MAX_RETRIEVAL_CHUNKS, authorized_user_id: str | None = None):
    """Wrapper for backward compatibility."""
    return hybrid_retrieve(query, k, authorized_user_id)


def rerank_evidence(query: str, retrieved_chunks: list, top_k: int = 5) -> list:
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
            kept: list = []
            for item in ranked:
                idx = int(item.get("id", -1))
                score = float(item.get("score", 0.0))
                if not (0 <= idx < len(retrieved_chunks)):
                    continue
                chunk = retrieved_chunks[idx]
                from_dense = bool((chunk.get("metadata") or {}).get("_from_dense", True))
                floor = MIN_RERANK_SCORE if from_dense else MIN_LEX_ONLY_RERANK_SCORE
                if score >= floor:
                    kept.append(chunk)
                if len(kept) >= top_k:
                    break
            return kept
        except Exception as e:
            print(f"[WARN] Remote rerank failed, keeping RRF order: {e}")
        return retrieved_chunks[:top_k]

    try:
        import torch
        tokenizer_rerank, model_rerank = _get_local_reranker()
        pairs = [[query[:10000], str(chunk.get("text", ""))[:100000]] for chunk in retrieved_chunks]
        inputs = tokenizer_rerank(pairs, padding=True, truncation=True, return_tensors="pt", max_length=512)

        with torch.no_grad():
            scores = model_rerank(**inputs).logits.view(-1).float()

        ranked_indices = torch.argsort(scores, descending=True).tolist()
        return [retrieved_chunks[i] for i in ranked_indices[:top_k]]
    except Exception as e:
        print(f"[WARN] Local reranker unavailable, keeping RRF order: {e}")
        return retrieved_chunks[:top_k]


CORPUS_DB_PATH = os.path.join(PROCESSED_DATA_DIR, "medical_corpus", "corpus.sqlite")

_AR_CORPUS_STOPWORDS = {
    "في", "من", "على", "عن", "الي", "الى", "مع", "هل", "ما", "ماذا", "كيف",
    "لماذا", "متى", "اين", "هذا", "هذه", "ذلك", "تلك", "انا", "انت", "هو", "هي",
    "هم", "نحن", "كان", "كانت", "يكون", "تكون", "ان", "انه", "انها", "لكن",
    "ولكن", "او", "و", "ثم", "فقد", "قد", "لقد", "عند", "عندي", "لدي", "منذ",
    "جدا", "بشكل", "فقط", "كل", "بعض", "غير", "بين", "بعد", "قبل", "خلال",
    "دون", "بدون", "التي", "الذي", "الذين", "وهو", "وهي", "وما", "ولا", "لم",
    "لن", "لا", "نعم", "اذا", "لو", "حتى", "علي", "عليه", "عليها", "فيها",
    "منها", "منه", "لها", "له", "بها", "به", "اريد", "اعاني", "اشعر", "احس",
    "دكتور", "طبيب", "سؤال", "استشارة", "السلام", "عليكم", "ورحمة", "الله",
    "وبركاته", "شكرا", "جزاكم", "خيرا", "عمري", "سنة", "سنوات", "يوم", "ايام",
    "شهر", "اشهر", "اسبوع", "اسابيع", "احيانا", "دائما", "ممكن", "هل", "يوجد",
}


def _normalize_corpus_text(text: str) -> str:
    s = unicodedata.normalize("NFKC", text or "").lower()
    s = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", s)
    s = re.sub(r"[أإآ]", "ا", s)
    s = s.replace("ى", "ي").replace("ة", "ه")
    s = re.sub(r"[^\w\s\u0600-\u06FF-]", " ", s)
    return " ".join(s.split())


def _extract_corpus_tokens(query: str, max_terms: int = 12) -> list[str]:
    norm = _normalize_corpus_text(query)
    seen: set[str] = set()
    terms: list[str] = []

    def _add(t: str) -> None:
        if len(t) < 2 or t in _AR_CORPUS_STOPWORDS or t in _QUERY_STOPWORDS or t.isdigit():
            return
        if t not in seen and len(terms) < max_terms:
            seen.add(t)
            terms.append(t)

    for tok in re.findall(r"[a-z0-9\u0600-\u06FF]{2,}", norm):
        _add(tok)
        # Mild Arabic proclitic/definite expansion so "والدوخه"/"السكري"/"بالقولون" match roots
        if re.search(r"[\u0600-\u06FF]", tok):
            stem = tok
            if len(stem) >= 5 and stem[0] in ("و", "ف", "ب", "ل", "ك"):
                stem = stem[1:]
                _add(stem)
            if stem.startswith("ال") and len(stem) >= 5:
                _add(stem[2:])
    return terms


def _build_fts_or_query(terms: list[str]) -> str:
    safe_terms = [t.replace('"', "") for t in terms if t]
    return " OR ".join(f'"{t}"' for t in safe_terms)


def search_medical_corpus(query: str, k: int = 4, db_path: str = CORPUS_DB_PATH) -> list[dict]:
    """Query the separate SQLite FTS5 medical corpus (Shifaa QA + EN-AR clinical pairs).

    Returned chunks carry ``citable=False`` and no publisher URL/title so they
    can support reasoning without ever entering user-facing citations.
    """
    if not isinstance(query, str) or not query.strip() or not os.path.exists(db_path):
        return []

    terms = _extract_corpus_tokens(query)
    if not terms:
        return []

    fts_query = _build_fts_or_query(terms)
    if not fts_query:
        return []

    k = max(1, min(int(k), 8))
    try:
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, check_same_thread=False)
    except Exception:
        return []

    try:
        rows = conn.execute(
            """
            SELECT d.source_kind, d.category, d.subcategory, d.text, d.en_text, bm25(corpus_fts) AS rank_score
            FROM corpus_fts f
            JOIN corpus_docs d ON d.id = f.rowid
            WHERE corpus_fts MATCH ?
            ORDER BY bm25(corpus_fts)
            LIMIT ?
            """,
            (fts_query, k * 8),
        ).fetchall()
    except Exception as e:
        print(f"[WARN] Medical corpus search failed: {e}")
        return []
    finally:
        conn.close()

    results: list[dict] = []
    seen_texts: set[str] = set()
    content_terms = [t for t in terms if t not in {"اسباب", "اعراض", "علاج", "تشخيص", "causes", "symptoms", "treatment"}]
    active_terms = set(content_terms or terms)
    min_token_hits = 1 if len(active_terms) <= 2 else 2

    # Prefer shifaa_qa among similarly relevant hits, while still ranking by true BM25
    ranked_rows = sorted(
        rows,
        key=lambda r: (
            float(r[5]) - (0.35 if r[0] == "shifaa_qa" else 0.0),
        ),
    )

    for source_kind, category, subcategory, text, en_text, _score in ranked_rows:
        text_str = str(text or "").strip()
        if not text_str:
            continue
        combined_doc_text = f"{text_str} {en_text or ''}"
        norm_doc_tokens = set(_extract_corpus_tokens(combined_doc_text, max_terms=80))
        overlap = len(active_terms & norm_doc_tokens)
        if overlap < min_token_hits:
            continue
        dedup_key = text_str[:120]
        if dedup_key in seen_texts:
            continue
        seen_texts.add(dedup_key)
        snippet = f"AR: {text_str}\nEN: {en_text}" if en_text else text_str
        results.append({
            "text": snippet[:AI_MAX_CONTEXT_CHARS],
            "metadata": {
                "corpus_type": "reference_context",
                "dataset": source_kind,
                "category": category or "",
                "subcategory": subcategory or "",
                "citable": False,
            },
        })
        if len(results) >= k:
            break

    return results


def bridge_arabic_to_english_terms(query: str, max_terms: int = 8, db_path: str = CORPUS_DB_PATH) -> str:
    """Extract high-precision English clinical terms from sentence-aligned EN-AR pairs."""
    if not isinstance(query, str) or not query.strip() or not os.path.exists(db_path):
        return ""

    raw_terms = _extract_corpus_tokens(query, max_terms=10)
    terms = [
        t
        for t in raw_terms
        if t not in {"اسباب", "اعراض", "علاج", "تشخيص", "سؤال", "استشاره", "مشكله", "حاله"}
    ]
    if len(terms) < 2:
        return ""

    fts_query = _build_fts_or_query(terms)
    try:
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, check_same_thread=False)
    except Exception:
        return ""

    try:
        rows = conn.execute(
            """
            SELECT d.text, d.en_text
            FROM corpus_fts f
            JOIN corpus_docs d ON d.id = f.rowid
            WHERE corpus_fts MATCH ? AND d.source_kind = 'clinical_pair' AND d.en_text IS NOT NULL
            ORDER BY bm25(corpus_fts)
            LIMIT 20
            """,
            (fts_query,),
        ).fetchall()
    except Exception:
        return ""
    finally:
        conn.close()

    term_set = set(terms)
    en_tokens: list[str] = []
    seen: set[str] = set()
    for ar_text, en_text in rows:
        ar_str = str(ar_text or "").strip()
        if not ar_str or len(ar_str) > 90:
            continue
        ar_tokens = set(_extract_corpus_tokens(ar_str, max_terms=20))
        if not (2 <= len(ar_tokens) <= 8):
            continue
        overlap_cnt = len(term_set & ar_tokens)
        # Require high recall of the clinical phrase itself so noisy prose never leaks into my_rag
        if overlap_cnt < 2 or (overlap_cnt / len(ar_tokens)) < 0.75:
            continue
        for tok in re.findall(r"[A-Za-z]{3,}", str(en_text or "").lower()):
            if tok in _QUERY_STOPWORDS or tok in seen:
                continue
            seen.add(tok)
            en_tokens.append(tok)
            if len(en_tokens) >= max_terms:
                return " ".join(en_tokens)
    return " ".join(en_tokens)


def retrieve_with_corpora(
    query: str,
    k: int = AI_MAX_RETRIEVAL_CHUNKS,
    authorized_user_id: str | None = None,
    english_query: str | None = None,
) -> dict:
    """Retrieve from the byte-identical publisher index AND the separate medical corpus index.

    Applies dialect-to-MSA normalization first, searches both original + MSA forms
    in the medical corpus, preserves full weight for approved publisher chunks, and
    only appends auxiliary non-citable corpus context without crowding out publishers.
    """
    extra_disabled = os.getenv("NUVIRA_DISABLE_EXTRA_CORPORA", "").strip() == "1"
    if extra_disabled:
        dialect_info = {
            "original": query,
            "msa_query": query,
            "combined_query": query,
            "matched": False,
            "changed": False,
            "applied_rules": [],
            "department": None,
        }
        primary_pub_q = english_query.strip() if isinstance(english_query, str) and english_query.strip() else query
        publisher_chunks = hybrid_retrieve(primary_pub_q, k=k, authorized_user_id=authorized_user_id)
        return {
            "publisher_chunks": publisher_chunks,
            "corpus_chunks": [],
            "fused_chunks": publisher_chunks,
            "dialect": dialect_info,
            "english_bridge": "",
        }

    dialect_info = map_dialect_query(query)
    combined_q = dialect_info["combined_query"]

    primary_pub_q = english_query.strip() if isinstance(english_query, str) and english_query.strip() else combined_q
    publisher_chunks = hybrid_retrieve(primary_pub_q, k=k, authorized_user_id=authorized_user_id)

    bridge_terms = bridge_arabic_to_english_terms(combined_q)
    if len(publisher_chunks) < k and bridge_terms:
        seen_pub = {str(c.get("text", ""))[:120] for c in publisher_chunks}
        bridged_chunks = hybrid_retrieve(bridge_terms, k=k, authorized_user_id=authorized_user_id)
        for chunk in bridged_chunks:
            key = str(chunk.get("text", ""))[:120]
            if key not in seen_pub:
                seen_pub.add(key)
                publisher_chunks.append(chunk)
                if len(publisher_chunks) >= k:
                    break

    corpus_chunks = search_medical_corpus(combined_q, k=min(4, max(1, int(k))))

    return {
        "publisher_chunks": publisher_chunks,
        "corpus_chunks": corpus_chunks,
        "fused_chunks": publisher_chunks + corpus_chunks,
        "dialect": dialect_info,
        "english_bridge": bridge_terms,
    }
