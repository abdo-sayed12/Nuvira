"""Natural speech for Nuvira answers.

The voice is chosen from the language *and* the dialect of the answer, the text
is cleaned for speech (no markdown, emoji, URLs, citation markers or reference
section), numbers and units are spoken as words in the target language, and the
pace is a little slower than default because the content is medical.

Prosody note: edge-tts builds its own SSML from each request, so the SSML
equivalent (prosody rate/pitch, pauses through punctuation) is applied through
the engine's rate/pitch parameters rather than a raw SSML string.

Voice names were captured from the engine on 2026-12-23 (backend/tts_voices.json,
309 voices) so no locale points at a retired voice.
"""

from __future__ import annotations

import hashlib
import re
from typing import AsyncIterator

VOICE_BY_LOCALE: dict[str, str] = {
    "ar-EG": "ar-EG-SalmaNeural",
    "ar-SA": "ar-SA-ZariyahNeural",
    "ar-AE": "ar-AE-FatimaNeural",
    "ar-MA": "ar-MA-MounaNeural",
    "ar-JO": "ar-JO-SanaNeural",
    "ar-SY": "ar-SY-AmanyNeural",
    "ar-IQ": "ar-IQ-RanaNeural",
    "ar-KW": "ar-KW-NouraNeural",
    "ar-LB": "ar-LB-LaylaNeural",
    "ar-QA": "ar-QA-AmalNeural",
    "en-US": "en-US-AvaMultilingualNeural",
    "en-GB": "en-GB-HollieNeural",
    "fr-FR": "fr-FR-YvetteNeural",
    "de-DE": "de-DE-TanjaNeural",
    "es-ES": "es-ES-ElviraNeural",
    "it-IT": "it-IT-IsabellaNeural",
    "ru-RU": "ru-RU-SvetlanaNeural",
    "zh-CN": "zh-CN-XiaoxiaoNeural",
    "ja-JP": "ja-JP-NanamiNeural",
    "ko-KR": "ko-KR-SunHiNeural",
    "tr-TR": "tr-TR-EmelNeural",
    "pt-BR": "pt-BR-FranciscaNeural",
    "pt-PT": "pt-PT-RaquelNeural",
    "hi-IN": "hi-IN-SwaraNeural",
    "ur-PK": "ur-PK-UzmaNeural",
    "fa-IR": "fa-IR-DilaraNeural",
    "id-ID": "id-ID-GadisNeural",
    "ms-MY": "ms-MY-YasminNeural",
    "nl-NL": "nl-NL-ColetteNeural",
    "pl-PL": "pl-PL-ZofiaNeural",
    "uk-UA": "uk-UA-PolinaNeural",
    "sv-SE": "sv-SE-SofieNeural",
    "da-DK": "da-DK-ChristelNeural",
    "nb-NO": "nb-NO-PernilleNeural",
    "fi-FI": "fi-FI-NooraNeural",
    "cs-CZ": "cs-CZ-VlastaNeural",
    "el-GR": "el-GR-AthinaNeural",
    "he-IL": "he-IL-HilaNeural",
    "th-TH": "th-TH-PremwadeeNeural",
    "vi-VN": "vi-VN-HoaiMyNeural",
    "ro-RO": "ro-RO-AlinaNeural",
    "hu-HU": "hu-HU-NoemiNeural",
    "bn-BD": "bn-BD-NabanitaNeural",
    "ta-IN": "ta-IN-PallaviNeural",
    "fil-PH": "fil-PH-BlessicaNeural",
}

DEFAULT_LOCALE: dict[str, str] = {
    "ar": "ar-SA", "en": "en-US", "fr": "fr-FR", "de": "de-DE", "es": "es-ES",
    "it": "it-IT", "ru": "ru-RU", "zh": "zh-CN", "ja": "ja-JP", "ko": "ko-KR",
    "tr": "tr-TR", "pt": "pt-BR", "hi": "hi-IN", "ur": "ur-PK", "fa": "fa-IR",
    "id": "id-ID", "ms": "ms-MY", "nl": "nl-NL", "pl": "pl-PL", "uk": "uk-UA",
    "sv": "sv-SE", "da": "da-DK", "nb": "nb-NO", "fi": "fi-FI", "cs": "cs-CZ",
    "el": "el-GR", "he": "he-IL", "th": "th-TH", "vi": "vi-VN", "ro": "ro-RO",
    "hu": "hu-HU", "bn": "bn-BD", "ta": "ta-IN", "fil": "fil-PH",
}

_ARABIC_DIALECTS = (
    ("ar-EG", ("دلوقتي", "عشان", "ازاي", "إزاي", "بقاله", "خالص", "مش", "كده", "كويس",
               "بتاع", "علشان", "هقدر", "محتاج", "عايز", "عاوز", "شويه", "شوية", "أوي", "اوي",
               "بقولك", "معاك", "حاسس", "ضهري", "وجعني", "امبارح", "النهاردة")),
    ("ar-SA", ("وش", "إيش", "ايش", "أبغى", "ابغى", "الحين", "يعطيك")),
    ("ar-MA", ("دابا", "بزاف", "واخا", "مزيان", "شنو")),
    ("ar-JO", ("هيك", "منيح", "كيفك")),
    ("ar-SY", ("شلون", "هلق", "كتير")),
    ("ar-IQ", ("هسه", "اكو", "زين")),
)

_SCRIPT_TO_LOCALE = (
    (r"[\u0600-\u06FF]", "ar"),
    (r"[\u0400-\u04FF]", "ru-RU"),
    (r"[\u4E00-\u9FFF]", "zh-CN"),
    (r"[\u3040-\u30FF]", "ja-JP"),
    (r"[\uAC00-\uD7AF]", "ko-KR"),
    (r"[\u0590-\u05FF]", "he-IL"),
    (r"[\u0E00-\u0E7F]", "th-TH"),
    (r"[\u0900-\u097F]", "hi-IN"),
    (r"[\u0B80-\u0BFF]", "ta-IN"),
    (r"[\u0980-\u09FF]", "bn-BD"),
    (r"[\u0370-\u03FF]", "el-GR"),
)

_AR_DIGITS = ("صفر", "واحد", "اثنان", "ثلاثة", "أربعة", "خمسة", "ستة", "سبعة", "ثمانية", "تسعة",
              "عشرة", "أحد عشر", "اثنا عشر", "ثلاثة عشر", "أربعة عشر", "خمسة عشر", "ستة عشر",
              "سبعة عشر", "ثمانية عشر", "تسعة عشر")
_EN_DIGITS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
              "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
              "seventeen", "eighteen", "nineteen")

_UNITS_AR = {
    "mmhg": "مليمتر زئبق", "mcg": "ميكروغرام", "mmol": "مليمول", "mg": "مليغرام",
    "kg": "كيلوغرام", "ml": "مليلتر", "cm": "سنتيمتر", "iu": "وحدة دولية",
    "bpm": "نبضة في الدقيقة", "°c": "درجة مئوية", "g": "غرام", "l": "لتر", "%": "بالمئة",
}
_UNITS_EN = {
    "mmhg": "millimeters of mercury", "mcg": "micrograms", "mmol": "millimoles",
    "mg": "milligrams", "kg": "kilograms", "ml": "milliliters", "cm": "centimeters",
    "iu": "international units", "bpm": "beats per minute", "°c": "degrees Celsius",
    "g": "grams", "l": "liters", "%": "percent",
}

_CACHE: dict[str, bytes] = {}
_CACHE_LIMIT = 300


def _ar_number(value: int) -> str:
    if 0 <= value < 20:
        return _AR_DIGITS[value]
    if value < 100:
        tens = ("", "", "عشرون", "ثلاثون", "أربعون", "خمسون", "ستون", "سبعون", "ثمانون", "تسعون")
        return tens[value // 10] if value % 10 == 0 else f"{_AR_DIGITS[value % 10]} و{tens[value // 10]}"
    if value < 1000:
        hundreds = ("", "مئة", "مئتان", "ثلاثمئة", "أربعمئة", "خمسمئة", "ستمئة", "سبعمئة", "ثمانمئة", "تسعمئة")
        rest = value % 100
        return hundreds[value // 100] if rest == 0 else f"{hundreds[value // 100]} و{_ar_number(rest)}"
    return str(value)


def _en_number(value: int) -> str:
    if 0 <= value < 20:
        return _EN_DIGITS[value]
    if value < 100:
        tens = ("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")
        return tens[value // 10] if value % 10 == 0 else f"{tens[value // 10]}-{_EN_DIGITS[value % 10]}"
    return str(value)


def _say_number(digits: str, language: str) -> str:
    try:
        value = int(digits)
    except ValueError:
        return digits
    if value > 9999:
        return digits
    return _ar_number(value) if language == "ar" else _en_number(value)


def _speak_numbers(text: str, language: str) -> str:
    units = _UNITS_AR if language == "ar" else _UNITS_EN if language == "en" else {}
    if units:
        for symbol in sorted(units, key=len, reverse=True):
            text = re.sub(
                r"(?<![\w])(\d+)\s*" + re.escape(symbol) + r"(?![\w])",
                lambda m, s=symbol: f"{_say_number(m.group(1), language)} {units[s]}",
                text,
                flags=re.IGNORECASE,
            )
    if language in ("ar", "en"):
        text = re.sub(r"(?<![\w])\d+(?![\w])", lambda m: _say_number(m.group(0), language), text)
    return text


def detect_locale(text: str, hint: str | None = None) -> str:
    """Locale for speech: script first, then Arabic dialect, then app language."""
    sample = text or ""
    for pattern, locale in _SCRIPT_TO_LOCALE:
        if re.search(pattern, sample):
            if locale == "ar":
                for dialect, markers in _ARABIC_DIALECTS:
                    if any(marker in sample for marker in markers):
                        return dialect
                return "ar-SA"
            return locale
    if re.search(r"[A-Za-z]", sample):
        try:
            from langdetect import detect as _detect

            code = (_detect(sample) or "en").split("-")[0].lower()
            if code == "zh":
                return "zh-CN"
            return DEFAULT_LOCALE.get(code, "en-US")
        except Exception:
            return "en-US"
    base = (hint or "en").split("-")[0].lower()
    return DEFAULT_LOCALE.get(base, "en-US")


def clean_for_speech(text: str) -> str:
    """Strip everything that must never be read aloud."""
    if not text:
        return ""
    cleaned = re.split(
        r"\n+\s*(?:📚\s*)?(?:المراجع الطبية الداعمة|المراجع|المصادر|Supporting References|References|Sources)\s*:?\s*\n",
        text,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]
    cleaned = re.sub(r"```[\s\S]*?```", " ", cleaned)
    cleaned = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", cleaned)
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", cleaned)
    cleaned = re.sub(r"https?://\S+", " ", cleaned)
    cleaned = re.sub(r"(?<![\w])www\.\S+", " ", cleaned)
    cleaned = re.sub(r"[*_`~|>#]+", " ", cleaned)
    cleaned = re.sub(r"-{3,}", " ", cleaned)
    cleaned = re.sub(r"^\s*[-•◦▪▫]\s*", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"\b(?:مرجع|Reference|المصدر)\s*:\s*", " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\[\s*\d+\s*\]", " ", cleaned)
    cleaned = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0E\uFE0F\u200D]", " ", cleaned)
    cleaned = re.sub(r"(as an AI|كذكاء اصطناعي|كنموذج لغوي)", " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r"\n{2,}", "\n", cleaned)
    return cleaned.strip()


def prepare(text: str, hint: str | None = None) -> tuple[str, str, str, str]:
    """Return (spoken text, locale, voice, rate)."""
    locale = detect_locale(text, hint)
    language = locale.split("-")[0]
    spoken = _speak_numbers(clean_for_speech(text), language)
    rate = "-8%" if language == "ar" else "-4%"
    voice = VOICE_BY_LOCALE.get(locale) or VOICE_BY_LOCALE[DEFAULT_LOCALE.get(language, "en-US")]
    return spoken, locale, voice, rate


def pitch_for(locale: str) -> str:
    return "-2Hz" if locale.startswith("ar") else "+0Hz"


def cache_get(key: str) -> bytes | None:
    return _CACHE.get(key)


def cache_put(key: str, audio: bytes) -> None:
    if len(_CACHE) > _CACHE_LIMIT:
        _CACHE.clear()
    _CACHE[key] = audio


def cache_key(voice: str, rate: str, pitch: str, text: str) -> str:
    return hashlib.md5(f"{voice}:{rate}:{pitch}:{text}".encode("utf-8")).hexdigest()


async def stream_audio(text: str, voice: str, rate: str, pitch: str) -> AsyncIterator[bytes]:
    import edge_tts

    communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            yield chunk["data"]


def fallback_voices(locale: str) -> list[str]:
    """Voice order to try when the preferred voice fails at request time."""
    language = locale.split("-")[0]
    ordered: list[str] = []
    if locale in VOICE_BY_LOCALE:
        ordered.append(VOICE_BY_LOCALE[locale])
    for key, voice in VOICE_BY_LOCALE.items():
        if key.startswith(language + "-") and voice not in ordered:
            ordered.append(voice)
    default = VOICE_BY_LOCALE.get(DEFAULT_LOCALE.get(language, "en-US"))
    if default and default not in ordered:
        ordered.append(default)
    if "en-US-AvaMultilingualNeural" not in ordered:
        ordered.append("en-US-AvaMultilingualNeural")
    return ordered
