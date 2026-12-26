"""Composition root.

This is the only module that knows which concrete implementation backs each
interface. Routers and services talk to the Protocols they declare; the wiring
happens here, which is why any of them can be replaced without editing the
others.
"""

from __future__ import annotations

from typing import AsyncIterator, Optional

from fastapi import Depends

from backend import config
from backend.services.auth_service import AuthService
from backend.services.chat_service import ChatLimits, ChatService
from backend.services.feedback_service import FeedbackService
from backend.services.tts_service import TtsService


# ---------------------------------------------------------------------------
# Chat collaborators
# ---------------------------------------------------------------------------
_retriever = None
_generator = None


def get_retriever():
    """The FAISS retriever, configured from the environment."""
    global _retriever
    if _retriever is None:
        import os

        from backend.retriever import FaissRetriever, RetrieverSettings

        _retriever = FaissRetriever(
            RetrieverSettings(
                embedding_model_name=config.EMBEDDING_MODEL_NAME,
                index_dir=os.path.join(config.PROCESSED_DATA_DIR, "my_rag"),
                max_chunks=config.AI_MAX_RETRIEVAL_CHUNKS,
                max_context_chars=config.AI_MAX_CONTEXT_CHARS,
                threads=config.EMBEDDING_THREADS,
                condition_map=config.CONDITION_MAP,
            )
        )
    return _retriever


def get_generator():
    """The Groq generator, configured from the environment."""
    global _generator
    if _generator is None:
        from backend.generator import GeneratorSettings, GroqGenerator

        _generator = GroqGenerator(
            GeneratorSettings(
                api_key=config.GROQ_API_KEY,
                model_name=config.LLM_MODEL_NAME,
                vision_model_name=config.VISION_MODEL_NAME,
                max_output_tokens=config.AI_MAX_OUTPUT_TOKENS,
                timeout_seconds=config.AI_PROVIDER_TIMEOUT_SECONDS,
                max_query_chars=config.AI_MAX_QUERY_CHARS,
                max_context_chars=config.AI_MAX_CONTEXT_CHARS,
                max_image_bytes=config.AI_MAX_IMAGE_BYTES,
            )
        )
    return _generator


def load_retriever(force: bool = False) -> bool:
    """Load the models. Called once from the app lifespan."""
    return get_retriever().load(force=force)


class SupabaseChatRepository:
    """Conversation storage in Supabase behind the ChatRepository interface."""

    async def create_conversation(self, user_id: str, title: str) -> Optional[str]:
        from backend.repositories import supabase

        if not supabase.is_configured():
            return None
        return await supabase.create_conversation(user_id, title)

    async def insert_message(
        self, conversation_id: str, user_id: str, role: str, content: str
    ) -> None:
        from backend.repositories import supabase

        if not supabase.is_configured():
            return
        await supabase.insert_message(conversation_id, user_id, role, content)


class SupabaseFeedbackRepository:
    async def upsert_feedback(self, user_id: str, message_id: str, feedback: str) -> None:
        from backend.repositories import supabase

        await supabase.upsert_feedback(user_id, message_id, feedback)


class SupabaseOwnershipChecker:
    """Answers "who owns this conversation?" for the authorization layer."""

    def is_configured(self) -> bool:
        from backend.repositories import supabase

        return supabase.is_configured()

    async def get_owner(self, conversation_id: str) -> Optional[str]:
        from backend import authorization
        from backend.repositories import supabase

        try:
            return await supabase.get_conversation_owner(conversation_id)
        except supabase.SupabaseUnavailable as error:
            raise authorization.OwnershipStoreUnavailable(str(error)) from error
        except supabase.SupabaseError as error:
            raise authorization.OwnershipStoreError(str(error)) from error


# ---------------------------------------------------------------------------
# Speech
# ---------------------------------------------------------------------------
async def edge_speaker(
    text: str, voice: str, rate: str, pitch: str
) -> AsyncIterator[bytes]:
    """Stream audio from edge-tts."""
    import edge_tts

    communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            yield chunk["data"]


async def groq_arabic_humanizer(text: str) -> str:
    """Rewrite an Arabic answer so it is read aloud like a doctor speaking."""
    if not config.GROQ_API_KEY:
        return text
    try:
        from groq import AsyncGroq

        client = AsyncGroq(api_key=config.GROQ_API_KEY)
        prompt = (
            "حول هذا النص الطبي إلى حديث طبيب بشري متصل بالعامية المصرية الراقية والمريحة. "
            "احذف أي بقايا عناوين رسمية، واضبط التشكيل الصوتي للكلمات العامية (مثل وَجَعَك، ضَهْرَك) ليقرأها محرك الصوت كنطق إنساني طبيعي 100%. "
            "استبدل النقاط الفاصلة بأدوات ربط طبيعية (مثل 'وكمان' أو 'عشان كده'). أخرج النص فقط دون أي تعليقات أو مقدمات:\n\n"
            f"{text}"
        )
        response = await client.chat.completions.create(
            model=config.TTS_MODEL_NAME,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
            max_tokens=1024,
            timeout=10.0,
        )
        return response.choices[0].message.content.strip()
    except Exception as error:
        print(f"Groq TTS processing failed: {error}")
        return text


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------
def decode_access_token(token: str):
    from backend.auth import _decode_token

    return _decode_token(token)


async def refresh_supabase_tokens(refresh_token: str) -> Optional[dict]:
    from backend.repositories import supabase

    return await supabase.refresh_access_token(refresh_token)


# ---------------------------------------------------------------------------
# FastAPI dependencies
# ---------------------------------------------------------------------------
_chat_service: Optional[ChatService] = None
_tts_service: Optional[TtsService] = None
_feedback_service: Optional[FeedbackService] = None
_auth_service: Optional[AuthService] = None
_ownership_checker: Optional[SupabaseOwnershipChecker] = None


def get_chat_service() -> ChatService:
    global _chat_service
    if _chat_service is None:
        from backend.repositories import supabase

        _chat_service = ChatService(
            retriever=get_retriever(),
            generator=get_generator(),
            repository=SupabaseChatRepository() if supabase.is_configured() else None,
            limits=ChatLimits(
                max_concurrent_requests=config.AI_MAX_CONCURRENT_REQUESTS,
                queue_timeout_seconds=config.AI_QUEUE_TIMEOUT_SECONDS,
                provider_timeout_seconds=config.AI_PROVIDER_TIMEOUT_SECONDS,
            ),
        )
    return _chat_service


def get_tts_service() -> TtsService:
    global _tts_service
    if _tts_service is None:
        _tts_service = TtsService(humanizer=groq_arabic_humanizer, speaker=edge_speaker)
    return _tts_service


def get_feedback_service() -> FeedbackService:
    global _feedback_service
    if _feedback_service is None:
        from backend.repositories import supabase

        _feedback_service = FeedbackService(
            SupabaseFeedbackRepository() if supabase.is_configured() else None
        )
    return _feedback_service


def get_auth_service() -> AuthService:
    global _auth_service
    if _auth_service is None:
        refresher = refresh_supabase_tokens if (
            config.SUPABASE_URL and config.SUPABASE_ANON_KEY
        ) else None
        _auth_service = AuthService(decode_token=decode_access_token, refresh_tokens=refresher)
    return _auth_service


def get_ownership_checker() -> SupabaseOwnershipChecker:
    global _ownership_checker
    if _ownership_checker is None:
        _ownership_checker = SupabaseOwnershipChecker()
    return _ownership_checker


def get_readiness_probe():
    """A callable that reports whether the service can answer requests."""

    def probe() -> bool:
        return get_retriever().is_ready() and bool(config.SUPABASE_URL)

    return probe


def readiness_detail() -> str:
    """The underlying error, trimmed, for an operator reading the health check."""
    error = get_retriever().load_error or ""
    return error[:200]


def readiness_reason() -> str:
    """Why the service is not ready, in words an operator can act on."""
    if not config.SUPABASE_URL:
        return "supabase_url_missing"
    return get_retriever().status()
