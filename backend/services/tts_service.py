"""Text-to-speech preparation and streaming.

The module owns the text cleanup, the language detection and the cache. The two
vendor-specific pieces are injected:

    humanizer(text) -> text      rewrites an Arabic answer for natural speech
    speaker(text, voice, rate, pitch) -> async iterator of audio bytes

Neither is imported here, so the module can be lifted into another project by
supplying different ones.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import AsyncIterator, Awaitable, Callable, Optional

Humanizer = Callable[[str], Awaitable[str]]
Speaker = Callable[[str, str, str, str], AsyncIterator[bytes]]

VOICE_MAP = {
    "ar": "ar-EG-SalmaNeural",
    "en": "en-US-AriaNeural",
    "es": "es-ES-ElviraNeural",
    "de": "de-DE-KatjaNeural",
    "fr": "fr-FR-DeniseNeural",
    "it": "it-IT-ElsaNeural",
    "zh-cn": "zh-CN-XiaoxiaoNeural",
    "ru": "ru-RU-SvetlanaNeural",
}
DEFAULT_VOICE = "en-US-AriaNeural"

_HEADER_LINE = re.compile(
    r"^(التقييم الأولي|التحليل الطبي والأسباب المحتملة|الإرشادات|المراجع|"
    r"Initial Assessment|Medical Analysis|Recommendations|References).*$",
    re.MULTILINE,
)


@dataclass(frozen=True)
class Speech:
    text: str
    voice: str
    rate: str
    pitch: str


class TtsService:
    def __init__(
        self,
        humanizer: Optional[Humanizer] = None,
        speaker: Optional[Speaker] = None,
        cache_size: int = 1000,
    ) -> None:
        self._humanizer = humanizer
        self._speaker = speaker
        self._cache_size = cache_size
        self._cache: dict[str, bytes] = {}

    async def prepare(self, text: str) -> Optional[Speech]:
        """Clean the text and pick a voice; None when there is nothing to say."""
        cleaned = clean_for_speech(text)
        if not cleaned:
            return None

        language = detect_language(cleaned)
        base_language = language.split("-")[0]

        if base_language == "ar" and self._humanizer is not None:
            cleaned = await self._humanizer(cleaned)

        voice = VOICE_MAP.get(base_language, DEFAULT_VOICE)
        rate = "+5%" if base_language == "ar" else "+0%"
        pitch = "-2Hz" if base_language == "ar" else "+0Hz"
        return Speech(text=cleaned, voice=voice, rate=rate, pitch=pitch)

    def cached(self, speech: Speech) -> Optional[bytes]:
        return self._cache.get(_cache_key(speech))

    async def stream(self, speech: Speech) -> AsyncIterator[bytes]:
        if self._speaker is None:
            raise RuntimeError("No speech backend configured")

        key = _cache_key(speech)
        audio = b""
        async for chunk in self._speaker(speech.text, speech.voice, speech.rate, speech.pitch):
            audio += chunk
            yield chunk

        if len(self._cache) > self._cache_size:
            self._cache.clear()
        self._cache[key] = audio


def _cache_key(speech: Speech) -> str:
    return hashlib.md5(
        f"{speech.voice}:{speech.rate}:{speech.pitch}:{speech.text}".encode()
    ).hexdigest()


def clean_for_speech(text: str) -> str:
    """Strip everything that should not be read aloud."""
    if "المراجع الطبية الداعمة" in text:
        text = text.split("المراجع الطبية الداعمة")[0]

    text = re.sub(r"(\*\*|##|\*|__|_|~|`|\||-{3,})", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = _HEADER_LINE.sub("", text)
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"^[\s]*[-*•◦▪▫]\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"https?:\/\/[^\s]+", "", text)
    text = re.sub(r"[\U00010000-\U0010ffff]", "", text)
    for emoji in ("🩺", "💡", "🚩", "📋", "👨‍⚕️", "📚"):
        text = text.replace(emoji, "")
    return text.replace("\n", " ").strip()


def detect_language(text: str) -> str:
    try:
        from langdetect import detect

        return detect(text)
    except Exception:
        return "en"
