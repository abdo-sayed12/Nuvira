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

from backend.arabic_sources import catalog_sources
from backend.dosing import contains_personal_dose, is_personal_dose_request, safe_dose_answer
from backend.english_sources import catalog_sources as english_catalog_sources
from backend.external_sources import search_verified_medical_web
from backend.generator import (
    greeting_response,
    no_verified_source_notice,
    no_verified_source_response,
    strip_ungrounded_references,
)
from backend.safety import detect_risk_level
from backend.scope import classify_scope, detect_language, refusal_text
from backend.sources_catalog import (
    is_arabic_text,
    resolve_source_metadata,
    select_language_matched_sources,
    verify_sources,
)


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
    """A source the client can show and link: a real, verified page."""

    title: str
    publisher: str = ""
    url: str = ""
    retrieved_at: Optional[str] = None


@dataclass(frozen=True)
class ChatAnswer:
    answer: str
    sources: list[ChatSource]
    conversation_id: Optional[str] = None
    risk_level: str = "normal"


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
        """Answer one question.

        The order comes from the release line: a red flag is answered before
        anything else, then the scope gate, then a greeting, and only then
        retrieval and generation. Only verified sources reach the model and the
        client.
        """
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

                answer = ""
                verified_source_dicts = []
                response_risk_level = "normal"

                search_query_context = final_message
                if len(clean_history) >= 2:
                    last_user = clean_history[-2]["content"]
                    last_asst = clean_history[-1]["content"]
                    search_query_context = (
                        f"Previous Context: {last_user} -> {last_asst}\n\n"
                        f"Current Complaint: {final_message}"
                    )

                # 1. Deterministic Safety Check
                safety_result = detect_risk_level(message)
                if safety_result["risk_level"] == "urgent":
                    return ChatAnswer(
                        answer=safety_result["guidance"],
                        sources=[],
                        risk_level="urgent"
                    )

                # 2. Scope gate: Nuvira answers health questions only.
                scope = classify_scope(message)
                if scope == "off_topic" and not file_base64:
                    return ChatAnswer(
                        answer=refusal_text(detect_language(message)),
                        sources=[],
                        risk_level="normal",
                    )

                # 3. Greeting Check
                greeting = greeting_response(final_message) if not file_base64 else None
                if greeting is not None:
                    answer = greeting
                    top_chunks = []
                    verified_source_dicts = []
                    catalog_dicts = []
                else:
                    from datetime import datetime, timezone
                    english_query = await asyncio.to_thread(self._generator.to_search_query, search_query_context)

                    retrieved_chunks = await asyncio.wait_for(
                        asyncio.to_thread(self._retriever.retrieve, english_query, 5, user_id),
                        timeout=self._limits.provider_timeout_seconds,
                    )
                    top_chunks = await asyncio.wait_for(
                        asyncio.to_thread(self._retriever.rerank, english_query, retrieved_chunks, 5),
                        timeout=self._limits.provider_timeout_seconds,
                    )

                    def _extract_verified_sources(chunks_list: list) -> list[dict]:
                        allowed_urls: set[str] = set()
                        candidates: list[dict] = []
                        for chunk in chunks_list:
                            meta = chunk.get("metadata", {}) or {}
                            resolved = resolve_source_metadata(meta)
                            if resolved:
                                allowed_urls.add(resolved["url"])
                                candidates.append({**resolved, "retrieved_at": retrieved_at})
                        return verify_sources(
                            candidates,
                            allowed_urls=allowed_urls,
                            max_items=5,
                            retrieved_at=retrieved_at,
                        )

                    retrieved_at = datetime.now(timezone.utc).isoformat()
                    verified_source_dicts = _extract_verified_sources(top_chunks)
                    catalog_dicts = []

                    if not top_chunks or not verified_source_dicts:
                        web_query = message if detect_language(message) == "en" else english_query
                        try:
                            external_chunks = await asyncio.wait_for(
                                asyncio.to_thread(search_verified_medical_web, web_query, 4),
                                timeout=5.0,
                            )
                        except Exception:
                            external_chunks = []
                        if external_chunks:
                            top_chunks = external_chunks
                            verified_source_dicts = _extract_verified_sources(top_chunks)

                    active_chunks = top_chunks if verified_source_dicts else []
                    raw_answer = await asyncio.wait_for(
                        asyncio.to_thread(self._generator.answer, final_message, active_chunks, final_file_base64, clean_history),
                        timeout=self._limits.provider_timeout_seconds,
                    )
                    cleaned_answer = strip_ungrounded_references(raw_answer)
                    # Personal doses are never acceptable, whatever the model produced.
                    if is_personal_dose_request(message) and contains_personal_dose(cleaned_answer):
                        print("Dosing guard: replaced a personal-dose answer with the safe response")
                        cleaned_answer = safe_dose_answer(
                            detect_language(cleaned_answer or message)
                        )
                    answer_is_arabic = is_arabic_text(cleaned_answer or message)

                    def _topic_catalog(catalog_fn):
                        """Pick catalog links from the patient's own words first.

                        The answer mentions everything the model explained (headache,
                        breathing, chest pain), so letting it drive the catalog pulled
                        stroke and asthma pages into a blood-pressure answer. The
                        question decides the topic; the answer only fills in when the
                        question alone matches too little.
                        """

                        def pick(topic_text, *, max_items=3, retrieved_at=None):
                            items = catalog_fn(message, max_items=max_items, retrieved_at=retrieved_at)
                            if items:
                                return items
                            return catalog_fn(topic_text, max_items=max_items, retrieved_at=retrieved_at)

                        return pick

                    verified_source_dicts = select_language_matched_sources(
                        answer_is_arabic=answer_is_arabic,
                        topic_text=f"{message}\n{cleaned_answer}",
                        retrieved_sources=verified_source_dicts,
                        catalog_sources_fn=_topic_catalog(catalog_sources),
                        english_catalog_sources_fn=_topic_catalog(english_catalog_sources),
                        max_items=5,
                        retrieved_at=retrieved_at,
                    )

                    if not verified_source_dicts:
                        notice = no_verified_source_notice(final_message)
                        answer = f"{notice}\n\n{cleaned_answer}".strip() if cleaned_answer else no_verified_source_response(final_message)
                    else:
                        answer = cleaned_answer
            finally:
                if acquired:
                    self._slots.release()

            stored_conversation_id = await self._persist(
                user_id, message, answer, conversation_id
            )
            return ChatAnswer(
                answer=answer,
                sources=[ChatSource(**source) for source in verified_source_dicts],
                conversation_id=stored_conversation_id or conversation_id,
                risk_level=response_risk_level,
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
