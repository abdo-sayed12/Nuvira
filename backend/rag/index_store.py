"""A FAISS index together with the chunks it points at.

Deliberately dependency-light: faiss holds the vectors, a JSON file holds the
chunk text and metadata. No document framework, no pickle, and nothing that
needs a model to be read.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Iterable, Sequence

INDEX_FILENAME = "index.faiss"
CHUNKS_FILENAME = "chunks.json"


@dataclass(frozen=True)
class SearchHit:
    text: str
    metadata: dict
    score: float


class FaissIndex:
    """Cosine-similarity index over normalized vectors."""

    def __init__(self, dimension: int) -> None:
        self.dimension = dimension
        self._index = None
        self._chunks: list[dict] = []

    # -- building ----------------------------------------------------------
    @classmethod
    def build(cls, vectors: Sequence[Sequence[float]], chunks: Sequence[dict]) -> "FaissIndex":
        import faiss
        import numpy as np

        matrix = np.asarray(vectors, dtype="float32")
        if matrix.ndim != 2:
            raise ValueError("vectors must be a 2D array")
        if len(chunks) != matrix.shape[0]:
            raise ValueError("one chunk per vector is required")

        faiss.normalize_L2(matrix)
        index = faiss.IndexFlatIP(matrix.shape[1])
        index.add(matrix)

        instance = cls(int(matrix.shape[1]))
        instance._index = index
        instance._chunks = [dict(chunk) for chunk in chunks]
        return instance

    # -- persistence -------------------------------------------------------
    def save(self, directory: str) -> None:
        import faiss

        os.makedirs(directory, exist_ok=True)
        faiss.write_index(self._index, os.path.join(directory, INDEX_FILENAME))
        with open(os.path.join(directory, CHUNKS_FILENAME), "w", encoding="utf-8") as handle:
            json.dump(self._chunks, handle, ensure_ascii=False)

    @classmethod
    def load(cls, directory: str) -> "FaissIndex | None":
        import faiss

        index_path = os.path.join(directory, INDEX_FILENAME)
        chunks_path = os.path.join(directory, CHUNKS_FILENAME)
        if not (os.path.exists(index_path) and os.path.exists(chunks_path)):
            return None

        index = faiss.read_index(index_path)
        with open(chunks_path, encoding="utf-8") as handle:
            chunks = json.load(handle)

        instance = cls(int(index.d))
        instance._index = index
        instance._chunks = chunks
        return instance

    # -- querying ----------------------------------------------------------
    @property
    def size(self) -> int:
        return len(self._chunks)

    def search(self, vector: Sequence[float], k: int = 5) -> list[SearchHit]:
        if self._index is None or not self._chunks:
            return []

        import faiss
        import numpy as np

        matrix = np.asarray([vector], dtype="float32")
        faiss.normalize_L2(matrix)
        scores, indices = self._index.search(matrix, min(k, len(self._chunks)))

        hits: list[SearchHit] = []
        for score, position in zip(scores[0], indices[0]):
            if position < 0 or position >= len(self._chunks):
                continue
            chunk = self._chunks[position]
            hits.append(
                SearchHit(
                    text=chunk.get("text", ""),
                    metadata=dict(chunk.get("metadata", {})),
                    score=float(score),
                )
            )
        return hits
