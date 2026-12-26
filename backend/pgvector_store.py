"""Supabase pgvector retrieval client for Nuvira.

Connects to Supabase PostgREST RPC (`match_medical_chunks`) over HTTPS using
SUPABASE_URL and SUPABASE_ANON_KEY (read-only via RLS + SECURITY INVOKER RPC),
keeping large vector indexes out of the Vercel serverless bundle.
"""

from __future__ import annotations

import os
from typing import Any, Optional

import httpx
import numpy as np

from backend.config import AI_MAX_CONTEXT_CHARS, SUPABASE_ANON_KEY, SUPABASE_URL


def _pgvector_config() -> tuple[str, str]:
    url = (os.getenv("SUPABASE_URL") or SUPABASE_URL or "").strip().rstrip("/")
    key = (os.getenv("SUPABASE_ANON_KEY") or SUPABASE_ANON_KEY or "").strip()
    return url, key


def is_pgvector_enabled() -> bool:
    """Return True when Supabase REST credentials are set and pgvector is enabled."""
    if os.getenv("NUVIRA_USE_PGVECTOR", "1").strip() == "0":
        return False
    url, key = _pgvector_config()
    return bool(url and key)


def format_vector_literal(vec: np.ndarray | list[float]) -> str:
    """Format a 1024-dim vector into PostgREST/pgvector text literal."""
    arr = np.asarray(vec, dtype="float32").reshape(-1)
    return "[" + ",".join(f"{float(x):.6f}" for x in arr.tolist()) + "]"


def pgvector_search(
    query_vector: np.ndarray | list[float],
    *,
    k: int = 5,
    min_similarity: float = 0.575,
    source_keys: Optional[list[str]] = None,
    citable: Optional[bool] = None,
    timeout_s: float = 5.0,
) -> Optional[list[dict[str, Any]]]:
    """Query public.match_medical_chunks in Supabase pgvector via PostgREST RPC.

    Returns list of normalized chunk dicts on success, or None if disabled/unreachable
    so callers can fall back gracefully to local FAISS/BM25.
    """
    if os.getenv("NUVIRA_USE_PGVECTOR", "1").strip() == "0":
        return None
    url, key = _pgvector_config()
    if not url or not key or query_vector is None:
        return None

    payload: dict[str, Any] = {
        "query_embedding": format_vector_literal(query_vector),
        "match_count": max(1, min(int(k), 50)),
        "min_similarity": float(min_similarity),
        "filter_source_keys": source_keys,
        "filter_citable": citable,
    }
    headers = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }

    try:
        resp = httpx.post(
            f"{url}/rest/v1/rpc/match_medical_chunks",
            json=payload,
            headers=headers,
            timeout=timeout_s,
        )
        resp.raise_for_status()
        rows = resp.json() or []
    except Exception as exc:
        print(f"[WARN] Supabase pgvector query failed: {exc}")
        return None

    chunks: list[dict[str, Any]] = []
    for row in rows:
        meta = dict(row.get("metadata") or {})
        meta.update({
            "source_key": str(row.get("source_key") or ""),
            "title": str(row.get("title") or meta.get("title") or ""),
            "publisher": str(row.get("publisher") or meta.get("publisher") or ""),
            "url": str(row.get("url") or meta.get("url") or ""),
            "language": str(row.get("language") or "en"),
            "citable": bool(row.get("citable", False)),
            "_similarity": float(row.get("similarity", 0.0)),
            "_from_dense": True,
            "_from_pgvector": True,
        })
        chunks.append({
            "text": str(row.get("content") or "")[:AI_MAX_CONTEXT_CHARS],
            "metadata": meta,
        })
    return chunks
