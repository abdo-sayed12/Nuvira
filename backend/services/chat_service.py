"""The chat pipeline.

This module knows nothing about HTTP and nothing about any concrete database,
model or vendor. It receives three collaborators and a set of limits, and it
can be copied into another project as long as those three interfaces are
implemented there:

    retriever   - finds and reranks evidence for a query
    generator   - turns a question plus evidence into an answer
    repository  - stores conversations and messages (optional)

Every collaborator is a Protocol below, so the module has no import of a
sibling implementation.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import io
from dataclasses import dataclass, field
from typing import Any, Optional, Protocol, Sequence


# ---------------------------------------------------------------------------
# Interfaces
# ---------------------------------------------------------------------------
class Retriever(Protocol):
    def retrieve(self, query: str, k: int, user_id: Optional[str]) -> list[dict]: ...

    def rerank(self, query: str, chunks: list[dict], top_k: int) -> list[dict]: ...


class Generator(Protocol):
    def to_search_query(self, text: str) -> str: ...

    def answer(
        self,
        message: str,
        chunks: list[dict],
        image_base64: Optional[str],
        history: list[dict],
    ) -> str: ...


class ChatRepository(Protocol):
    async def create_conversation(self, user_id: str, title: str) -> Optional[str]: ...

    async def insert_message(
        self, conversation_id: str, user_id: str, role: str, content: str
    ) -> None: ...


# ---------------------------------------------------------------------------
# Values
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ChatLimits:
    max_concurrent_requests: int = 4
    queue_timeout_seconds: float = 20.0
    provider_timeout_seconds: float = 60.0
    max_retrieval_chunks: int = 3
    max_reranked_chunks: int = 3


@dataclass(frozen=True)
class ChatSource:
    section_name: str
    section_number: str
    text: str


@dataclass(frozen=True)
class ChatAnswer:
    answer: str
    sources: list[ChatSource]
    conversation_id: Optional[str] = None


# ---------------------------------------------------------------------------
# Errors. The caller decides which HTTP status each one becomes.
# ---------------------------------------------------------------------------
class ChatError(Exception):
    """Base class for chat failures."""


class DuplicateRequest(ChatError):
    """The same user already has an identical request in flight."""


class AssistantBusy(ChatError):
    """No processing slot became free in time."""


class InvalidRequest(ChatError):
    """The pipeline rejected the request as invalid."""


class AssistantUnavailable(ChatError):
    """Anything else went wrong while producing the answer."""


class AssistantTimeout(ChatError):
    """A pipeline step exceeded its timeout."""


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------
class ChatService:
    def __init__(
        self,
        retriever: Retriever,
        generator: Generator,
        repository: Optional[ChatRepository] = None,
        limits: ChatLimits = ChatLimits(),
    ) -> None:
        self._retriever = retriever
        self._generator = generator
        self._repository = repository
        self._limits = limits
        self._slots = asyncio.Semaphore(limits.max_concurrent_requests)
        self._inflight: set[str] = set()
        self._inflight_lock = asyncio.Lock()

    # -- public ------------------------------------------------------------
    async def answer(
        self,
        user_id: str,
        message: str,
        conversation_id: Optional[str] = None,
        history: Any = None,
        file_base64: Optional[str] = None,
    ) -> ChatAnswer:
        request_key = hashlib.sha256(f"{user_id}|{message}".encode("utf-8")).hexdigest()
        async with self._inflight_lock:
            if request_key in self._inflight:
                raise DuplicateRequest("A matching request is already being processed")
            self._inflight.add(request_key)

        acquired = False
        try:
            try:
                await asyncio.wait_for(
                    self._slots.acquire(), timeout=self._limits.queue_timeout_seconds
                )
                acquired = True
            except asyncio.TimeoutError:
                raise AssistantBusy("The clinical assistant is busy. Please try again shortly.")

            try:
                pdf_text, final_file_base64 = self._read_attachment(file_base64)

                final_message = message
                if pdf_text:
                    final_message += f"\n\n[ATTACHED MEDICAL DOCUMENT (PDF)]:\n{pdf_text}"

                clean_history = self._clean_history(history)

                search_query_context = final_message
                if len(clean_history) >= 2:
                    last_user = clean_history[-2]["content"]
                    last_asst = clean_history[-1]["content"]
                    search_query_context = (
                        f"Previous Context: {last_user} -> {last_asst}\n\n"
                        f"Current Complaint: {final_message}"
                    )

                english_query = await asyncio.to_thread(
                    self._generator.to_search_query, search_query_context
                )
                retrieved_chunks = await asyncio.wait_for(
                    asyncio.to_thread(
                        self._retriever.retrieve,
                        english_query,
                        self._limits.max_retrieval_chunks,
                        user_id,
                    ),
                    timeout=self._limits.provider_timeout_seconds,
                )
                top_chunks = await asyncio.wait_for(
                    asyncio.to_thread(
                        self._retriever.rerank,
                        english_query,
                        retrieved_chunks,
                        self._limits.max_reranked_chunks,
                    ),
                    timeout=self._limits.provider_timeout_seconds,
                )
                answer = await asyncio.wait_for(
                    asyncio.to_thread(
                        self._generator.answer,
                        final_message,
                        top_chunks,
                        final_file_base64,
                        clean_history,
                    ),
                    timeout=self._limits.provider_timeout_seconds,
                )
            finally:
                if acquired:
                    self._slots.release()

            sources = self._sources(top_chunks)
            stored_conversation_id = await self._persist(
                user_id, message, answer, conversation_id
            )
            return ChatAnswer(
                answer=answer,
                sources=sources,
                conversation_id=stored_conversation_id or conversation_id,
            )

        except asyncio.TimeoutError:
            raise AssistantTimeout("The clinical assistant timed out. Please try again.")
        except (DuplicateRequest, AssistantBusy, AssistantTimeout):
            raise
        except ValueError as error:
            raise InvalidRequest("Invalid clinical request") from error
        except Exception as error:
            raise AssistantUnavailable(
                "The clinical assistant is temporarily unavailable"
            ) from error
        finally:
            async with self._inflight_lock:
                self._inflight.discard(request_key)

    # -- pipeline steps ----------------------------------------------------
    @staticmethod
    def _read_attachment(file_base64: Optional[str]) -> tuple[str, Optional[str]]:
        """Return (pdf text, remaining image payload).

        A PDF is turned into text and no longer sent as an image; anything else
        is passed through to the generator untouched.
        """
        if not file_base64:
            return "", None
        if not file_base64.startswith("data:application/pdf;base64,"):
            return "", file_base64

        import pypdf

        b64_data = file_base64.split(",", 1)[-1]
        pdf_bytes = base64.b64decode(b64_data)
        try:
            reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
            extracted = []
            for page in reader.pages:
                text = page.extract_text()
                if text:
                    extracted.append(text)
            return "\n".join(extracted), None
        except Exception as error:  # a broken PDF must not fail the answer
            print("Error extracting PDF:", error)
            return "", None

    @staticmethod
    def _clean_history(history: Any) -> list[dict]:
        clean_history: list[dict] = []
        if not history or not isinstance(history, list):
            return clean_history
        for msg in history:
            try:
                role = ""
                content = ""
                if hasattr(msg, "role"):
                    role = str(getattr(msg, "role", "")).lower()
                    content = str(getattr(msg, "content", "")).strip()
                elif isinstance(msg, dict):
                    role = str(msg.get("role", "")).lower()
                    content = str(msg.get("content", "")).strip()

                if not content or "Welcome to Nuvira" in content:
                    continue
                if role not in ["user", "assistant"]:
                    role = "user"
                clean_history.append({"role": role, "content": content})
            except Exception:
                continue
        return clean_history

    @staticmethod
    def _sources(chunks: Sequence[dict]) -> list[ChatSource]:
        sources: list[ChatSource] = []
        for chunk in chunks:
            meta = chunk.get("metadata", {})
            sources.append(
                ChatSource(
                    section_name=meta.get("section_name", "Unknown"),
                    section_number=meta.get("section_number", "Unknown"),
                    text=chunk.get("text", ""),
                )
            )
        return sources

    async def _persist(
        self,
        user_id: str,
        message: str,
        answer: str,
        conversation_id: Optional[str],
    ) -> Optional[str]:
        """Store the exchange when a repository is configured. Never raises."""
        if self._repository is None:
            return None
        try:
            stored_id = conversation_id
            if not stored_id:
                stored_id = await self._repository.create_conversation(
                    user_id, message[:50]
                )
            if stored_id:
                await self._repository.insert_message(
                    stored_id, user_id, "user", message
                )
                await self._repository.insert_message(
                    stored_id, user_id, "assistant", answer
                )
            return stored_id
        except Exception as error:
            print("Warning: Failed to persist chat history:", error)
            return None
