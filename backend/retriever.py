"""Retrieval over the FAISS index.

The class takes everything it needs as an argument, so it can be copied into
another project with a different model, a different index and different limits.
It imports no project configuration.

There is no reranker. A cross-encoder cost hundreds of megabytes for a second
pass over at most a handful of chunks; the retrieval order is used as it comes
back from the index, and `rerank` exists only so the pipeline interface stays
stable.
"""

from __future__ import annotations

import os
import re
import threading
from dataclasses import dataclass, field
from typing import Optional

from backend.rag.index_store import FaissIndex, SearchHit

_SECTION = re.compile(r"^(\d+[\.\d]*)\s+([^\n]{3,60})\n")


@dataclass(frozen=True)
class RetrieverSettings:
    embedding_model_name: str
    index_dir: str
    max_chunks: int = 8
    max_context_chars: int = 12000
    threads: int = 1
    condition_map: dict[str, str] = field(default_factory=dict)


class FaissRetriever:
    def __init__(self, settings: RetrieverSettings) -> None:
        self.settings = settings
        self.index: Optional[FaissIndex] = None
        self.load_error: Optional[str] = None
        self.load_stage: Optional[str] = None
        self._bm25 = None
        self._bm25_chunks: list[dict] = []
        self._embedder = None
        self._lock = threading.Lock()

    # -- loading -----------------------------------------------------------
    def load(self, force: bool = False) -> bool:
        """Load the index and, when it is available, the embedding model.

        The two halves fail independently on purpose: a host that could not
        install the model runtime can still answer from the lexical index.
        """
        with self._lock:
            if not force and self.index is not None and (
                self._embedder is not None or self._bm25 is not None
            ):
                return True

            # The embedding model. Optional.
            self.load_stage = "model"
            try:
                from fastembed import TextEmbedding

                # A serverless host only guarantees a writable temporary
                # directory. fastembed caches the model in the home directory by
                # default, which is read-only there, so point it at the
                # temporary directory unless the operator set a path.
                if not os.environ.get("FASTEMBED_CACHE_PATH"):
                    import tempfile

                    os.environ["FASTEMBED_CACHE_PATH"] = os.path.join(
                        tempfile.gettempdir(), "fastembed"
                    )

                self._embedder = TextEmbedding(
                    model_name=self.settings.embedding_model_name,
                    threads=self.settings.threads,
                )
                self.load_error = None
            except Exception as error:  # noqa: BLE001 - reported through status()
                self._embedder = None
                self.load_error = f"{type(error).__name__}: {error}"
                print("Embedding model unavailable:", self.load_error)

            # The index. Required.
            self.load_stage = "index"
            try:
                self.index = FaissIndex.load(self.settings.index_dir)
            except Exception as error:  # noqa: BLE001 - reported through status()
                self.index = None
                self.load_error = f"{type(error).__name__}: {error}"
                print("Index load failed:", self.load_error)

            self._build_lexical_index()

            if self.index is None:
                self.load_error = self.load_error or f"no index in {self.settings.index_dir}"
                print("Retriever load failed:", self.load_error)
                return False

            print(f"Loaded index with {self.index.size} chunks")
            return True

    def _build_lexical_index(self) -> None:
        """A BM25 index over the same chunks, used when no model is available."""
        try:
            import json

            from rank_bm25 import BM25Okapi

            path = os.path.join(self.settings.index_dir, "chunks.json")
            with open(path, "r", encoding="utf-8") as handle:
                chunks = json.load(handle)
            if not chunks:
                return
            self._bm25_chunks = chunks
            self._bm25 = BM25Okapi([str(chunk.get("text", "")).lower().split() for chunk in chunks])
        except Exception as error:  # noqa: BLE001 - lexical search is optional
            print("Lexical index unavailable:", error)
            self._bm25 = None
            self._bm25_chunks = []

    def is_ready(self) -> bool:
        return self.index is not None and (
            self._embedder is not None or self._bm25 is not None
        )

    def is_degraded(self) -> bool:
        """True when answers come from lexical search instead of embeddings."""
        return self.is_ready() and self._embedder is None

    def status(self) -> str:
        """A short machine-readable reason the retriever is or is not usable."""
        if self.index is not None and self._embedder is not None:
            return "ready"
        if self.is_ready():
            return "ready_degraded_lexical" if self._embedder is None else "ready"
        if self.load_error and self.load_stage == "model":
            return "embedding_model_unavailable"
        if self.load_error and self.load_stage == "index":
            return "index_unavailable"
        return "not_loaded"

    # -- querying ----------------------------------------------------------
    def extract_condition(self, query: str) -> Optional[str]:
        lowered = query.lower()
        for condition in self.settings.condition_map:
            if condition in lowered:
                return condition
        return None

    def _embed(self, query: str) -> Optional[list[float]]:
        if self._embedder is None:
            self.load()
        if self._embedder is None:
            return None
        return next(iter(self._embedder.embed([query]))).tolist()

    def retrieve(
        self,
        query: str,
        k: Optional[int] = None,
        authorized_user_id: Optional[str] = None,
    ) -> list[dict]:
        if not isinstance(query, str) or not query.strip():
            return []

        max_chunks = self.settings.max_chunks
        k = max(1, min(int(k if k is not None else max_chunks), max_chunks))
        if self.index is None:
            return []

        vector = self._embed(query)
        if vector is None:
            hits = self._lexical_hits(query, limit=max(k * 3, 6))
        else:
            # Ask for more than we need: some hits are filtered out below.
            hits = self.index.search(vector, k=max(k * 3, 6))

        retrieved: list[dict] = []
        for hit in hits:
            metadata = dict(hit.metadata)
            owner_id = metadata.get("owner_id")
            allowed_users = metadata.get("allowed_user_ids")

            if owner_id and str(owner_id) != str(authorized_user_id):
                continue
            if allowed_users is not None:
                if not isinstance(allowed_users, (list, tuple, set)) or str(
                    authorized_user_id
                ) not in {str(value) for value in allowed_users}:
                    continue
            if (
                metadata.get("visibility") == "private"
                and not owner_id
                and allowed_users is None
            ):
                continue

            text = str(hit.text)[: self.settings.max_context_chars]

            if not metadata.get("section_number") or not metadata.get("section_name"):
                match = _SECTION.match(text + "\n")
                if match:
                    metadata.setdefault("section_number", match.group(1))
                    metadata.setdefault("section_name", match.group(2).strip())
                else:
                    first_line = text.split("\n")[0].strip()
                    if len(first_line) < 100:
                        metadata.setdefault("section_name", first_line)

            metadata.setdefault("score", round(hit.score, 4))
            retrieved.append({"text": text, "metadata": metadata})

        condition = self.extract_condition(query)
        if not condition:
            return retrieved[:k]

        section_num = self.settings.condition_map[condition]
        filtered = [
            chunk
            for chunk in retrieved
            if not chunk["metadata"].get("section_number")
            or str(chunk["metadata"]["section_number"]).startswith(section_num)
            or "general" in str(chunk["metadata"]["section_number"]).lower()
        ]
        return filtered[:k]

    def _lexical_hits(self, query: str, limit: int) -> list[SearchHit]:
        """BM25 over the same chunks: no model, no network, deterministic."""
        if self._bm25 is None or not self._bm25_chunks:
            return []
        scores = self._bm25.get_scores(str(query).lower().split())
        ranked = sorted(range(len(scores)), key=lambda index: scores[index], reverse=True)
        hits: list[SearchHit] = []
        for position in ranked[:limit]:
            if scores[position] <= 0:
                continue
            chunk = self._bm25_chunks[position]
            hits.append(
                SearchHit(
                    text=str(chunk.get("text", "")),
                    metadata=dict(chunk.get("metadata", {})),
                    score=float(scores[position]),
                )
            )
        return hits

    def rerank(self, query: str, retrieved_chunks: list, top_k: int = 3) -> list[dict]:
        """No reranker: keep the retrieval order and cut to top_k."""
        return retrieved_chunks[: max(1, min(int(top_k), 5))]
