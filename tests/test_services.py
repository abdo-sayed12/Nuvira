"""Unit tests for the extracted services.

These import the service modules directly. Nothing here needs a database, a
model or the FastAPI app, which is the point of the split.
"""

import pytest

from backend.services.chat_service import (
    AssistantUnavailable,
    ChatAnswer,
    ChatLimits,
    ChatService,
    DuplicateRequest,
)
from backend.services.feedback_service import FeedbackService, FeedbackUnavailable
from backend.services.tts_service import TtsService, clean_for_speech


class StubRetriever:
    def __init__(self, chunks=None):
        self.chunks = chunks if chunks is not None else [
            {
                "text": "evidence",
                "metadata": {
                    "url": "https://www.who.int/news-room/fact-sheets/detail/hypertension",
                    "title": "Hypertension",
                    "publisher": "World Health Organization (WHO)",
                },
            }
        ]

    def retrieve(self, query, k, user_id):
        return self.chunks

    def rerank(self, query, chunks, top_k):
        return chunks[:top_k]


class StubGenerator:
    def __init__(self, fail=False):
        self.fail = fail

    def to_search_query(self, text):
        return "english query"

    def answer(self, message, chunks, image_base64, history):
        if self.fail:
            raise RuntimeError("provider exploded")
        return "an answer"


class StubRepository:
    def __init__(self):
        self.conversations = []
        self.messages = []

    async def create_conversation(self, user_id, title):
        conversation_id = f"conv-{len(self.conversations) + 1}"
        self.conversations.append((user_id, title))
        return conversation_id

    async def insert_message(self, conversation_id, user_id, role, content):
        self.messages.append((conversation_id, user_id, role, content))


@pytest.fixture
def service():
    return ChatService(
        retriever=StubRetriever(),
        generator=StubGenerator(),
        repository=StubRepository(),
        limits=ChatLimits(),
    )


async def test_answer_returns_sources_and_stores_conversation(service):
    result = await service.answer(user_id="u1", message="what causes high blood pressure")

    assert isinstance(result, ChatAnswer)
    assert result.answer == "an answer"
    assert result.sources[0].title == "Hypertension"
    assert result.conversation_id == "conv-1"
    assert service._repository.messages[-1][2] == "assistant"


async def test_identical_request_in_flight_is_rejected():
    service = ChatService(retriever=StubRetriever(), generator=StubGenerator())
    service._inflight.add(__import__("hashlib").sha256(b"u1|what causes high blood pressure").hexdigest())

    with pytest.raises(DuplicateRequest):
        await service.answer(user_id="u1", message="what causes high blood pressure")


async def test_provider_failure_becomes_unavailable():
    service = ChatService(retriever=StubRetriever(), generator=StubGenerator(fail=True))
    with pytest.raises(AssistantUnavailable):
        await service.answer(user_id="u1", message="what causes high blood pressure")


async def test_repository_failure_does_not_fail_the_answer():
    class BrokenRepository(StubRepository):
        async def create_conversation(self, user_id, title):
            raise RuntimeError("database down")

    service = ChatService(
        retriever=StubRetriever(), generator=StubGenerator(), repository=BrokenRepository()
    )
    result = await service.answer(user_id="u1", message="what causes high blood pressure")
    assert result.answer == "an answer"
    assert result.conversation_id is None


def test_clean_for_speech_strips_markup_and_references():
    text = "## العنوان\n**نص** [link](https://example.com)\n📚 المراجع الطبية الداعمة\nمرجع"
    cleaned = clean_for_speech(text)
    assert "*" not in cleaned
    assert "https://" not in cleaned
    assert "مرجع" not in cleaned


async def test_tts_prepare_returns_none_for_empty_text():
    assert await TtsService().prepare("   ") is None


async def test_tts_caches_streamed_audio():
    async def speaker(text, voice, rate, pitch):
        yield b"abc"

    service = TtsService(speaker=speaker)
    speech = await service.prepare("hello there")
    assert speech is not None
    assert service.cached(speech) is None

    audio = b"".join([chunk async for chunk in service.stream(speech)])
    assert audio == b"abc"
    assert service.cached(speech) == b"abc"


async def test_feedback_without_repository_is_a_no_op():
    await FeedbackService().record("u1", "m1", "up")


async def test_feedback_repository_failure_is_reported():
    class BrokenRepository:
        async def upsert_feedback(self, user_id, message_id, feedback):
            raise RuntimeError("database down")

    with pytest.raises(FeedbackUnavailable):
        await FeedbackService(BrokenRepository()).record("u1", "m1", "up")
