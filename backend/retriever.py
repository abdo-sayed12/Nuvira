"""FAISS retrieval and reranking.

The class below takes every value it needs as an argument, so it can be copied
into another project with different models, a different index and different
limits. It imports no project configuration.

Loading is explicit: constructing the object is free, and load() does the
downloading. That keeps application import time independent of model size.
"""

from __future__ import annotations

import os
import re
import threading
from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class RetrieverSettings:
    embedding_model_name: str
    reranker_model_name: str
    index_dir: str
    max_chunks: int = 8
    max_context_chars: int = 12000
    condition_map: dict[str, str] = field(default_factory=dict)


class FaissRetriever:
    def __init__(self, settings: RetrieverSettings) -> None:
        self.settings = settings
        self.vectorstore = None
        self.tokenizer_rerank = None
        self.model_rerank = None
        self.load_error: Optional[str] = None
        self._lock = threading.Lock()

    # -- loading -----------------------------------------------------------
    def load(self, force: bool = False) -> bool:
        """Load the index and the reranker. True when the index is usable."""
        with self._lock:
            if not force and self.vectorstore is not None and self.model_rerank is not None:
                return True

            from langchain_community.embeddings import HuggingFaceEmbeddings
            from langchain_community.vectorstores import FAISS
            from transformers import AutoModelForSequenceClassification, AutoTokenizer

            index_dir = self.settings.index_dir
            print(f"DB_DIR: {index_dir}")
            embeddings = HuggingFaceEmbeddings(model_name=self.settings.embedding_model_name)

            index_file = os.path.join(index_dir, "index.faiss")
            if os.path.exists(index_file):
                self.vectorstore = FAISS.load_local(
                    index_dir, embeddings, allow_dangerous_deserialization=True
                )
                print("Loaded vectorstore")
            else:
                self.vectorstore = None
                print("No index.faiss found")

            self.tokenizer_rerank = AutoTokenizer.from_pretrained(
                self.settings.reranker_model_name
            )
            self.model_rerank = AutoModelForSequenceClassification.from_pretrained(
                self.settings.reranker_model_name
            )
            self.model_rerank.eval()
            self.load_error = None
            return self.vectorstore is not None

    def is_ready(self) -> bool:
        return self.vectorstore is not None

    def _ensure_reranker(self) -> None:
        if self.tokenizer_rerank is None or self.model_rerank is None:
            self.load()
        if self.tokenizer_rerank is None or self.model_rerank is None:
            raise RuntimeError("The reranker is not loaded")

    # -- querying ----------------------------------------------------------
    def extract_condition(self, query: str) -> Optional[str]:
        query_lower = query.lower()
        for condition in self.settings.condition_map:
            if condition in query_lower:
                return condition
        return None

    def retrieve(self, query: str, k: Optional[int] = None, authorized_user_id: Optional[str] = None) -> list[dict]:
        max_chunks = self.settings.max_chunks
        if not isinstance(query, str) or not query.strip():
            return []
        k = max(1, min(int(k if k is not None else max_chunks), max_chunks))

        if self.vectorstore is None:
            return []

        docs = self.vectorstore.similarity_search(query, k=k)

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
            text_content = str(doc.page_content)[: self.settings.max_context_chars]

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

        condition = self.extract_condition(query)
        if not condition:
            print("No condition found")
            return retrieved_chunks

        section_num = self.settings.condition_map[condition]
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

    def rerank(self, query: str, retrieved_chunks: list, top_k: int = 3) -> list[dict]:
        if not retrieved_chunks:
            return []

        self._ensure_reranker()

        import torch

        top_k = max(1, min(int(top_k), 5))
        retrieved_chunks = retrieved_chunks[: self.settings.max_chunks]
        pairs = [
            [query[:10000], str(chunk.get("text", ""))[:100000]]
            for chunk in retrieved_chunks
        ]
        inputs = self.tokenizer_rerank(
            pairs, padding=True, truncation=True, return_tensors="pt", max_length=512
        )

        with torch.no_grad():
            scores = self.model_rerank(**inputs).logits.view(-1).float()

        ranked_indices = torch.argsort(scores, descending=True).tolist()
        reranked_chunks = [retrieved_chunks[i] for i in ranked_indices[:top_k]]
        print(f"Reranked chunks: {len(reranked_chunks)}")
        return reranked_chunks
