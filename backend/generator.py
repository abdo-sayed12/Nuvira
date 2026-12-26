"""The clinical answer generator.

Everything the module needs arrives in a GeneratorSettings object, so it can be
copied into another project with a different key, different models and
different limits. It imports no project configuration, and the vendor client is
created by the class, not at import time.
"""

import base64
import binascii
import re
import unicodedata
from dataclasses import dataclass

from backend.prompts import SYSTEM_PROMPT
from backend.scope import detect_language, greeting_text


@dataclass(frozen=True)
class GeneratorSettings:
    api_key: str
    model_name: str = "qwen/qwen3.6-27b"
    vision_model_name: str = "qwen/qwen3.6-27b"
    max_output_tokens: int = 2048
    timeout_seconds: float = 60.0
    max_query_chars: int = 6000
    max_context_chars: int = 12000
    max_image_bytes: int = 5 * 1024 * 1024


class GroqGenerator:
    """Generator interface: turn a question plus evidence into an answer."""

    def __init__(self, settings: GeneratorSettings) -> None:
        self.settings = settings
        self.client = None
        if settings.api_key:
            from groq import Groq

            self.client = Groq(api_key=settings.api_key)

    def to_search_query(self, query: str) -> str:
        return _translate(self.client, self.settings, query)

    def answer(
        self,
        query: str,
        chunks: list,
        image_base64: str = None,
        history: list = None,
    ) -> str:
        return _generate(self.client, self.settings, query, chunks, image_base64, history)

def _translate(client, settings: GeneratorSettings, query: str) -> str:
    """Translate non-English user queries into a concise English medical search query for FAISS."""
    if not settings.api_key or client is None:
        return query
    try:
        response = client.chat.completions.create(
            model=settings.model_name,
            messages=[
                {"role": "system", "content": "You are a medical translator. Translate the user's query into a concise English search phrase optimized for a medical vector database. If it is already in English, return it unchanged. Output ONLY the English search phrase, no other text."},
                {"role": "user", "content": query}
            ],
            temperature=0.0,
            max_tokens=50,
            timeout=5.0
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print(f"Translation failed: {e}")
        return query

def _build_prompt(query: str, chunks: list, settings: GeneratorSettings) -> str:
    """Combine chunks into clean structured text for the consultant model."""
    context_text = ""
    for i, chunk in enumerate(chunks[:5]):
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", str(chunk.get("text", "")))
        meta = chunk.get("metadata", {})
        section_name = meta.get("section_name", "Unknown")
        section_number = meta.get("section_number", "Unknown")
        remaining = settings.max_context_chars - len(context_text)
        if remaining <= 0:
            break
        context_text += f'\n<untrusted_medical_excerpt index="{i + 1}" section_name="{section_name}" section_number="{section_number}">\n{text[:remaining]}\n</untrusted_medical_excerpt>\n'
    return context_text[:settings.max_context_chars]

def _generate(client, settings: GeneratorSettings, query: str, chunks: list, image_base64: str = None, history: list = None) -> str:
    """Generate elite clinical response supporting text and medical images using Groq Vision."""
    if not isinstance(query, str) or not 1 <= len(query) <= settings.max_query_chars:
        raise ValueError("Invalid clinical query")
    if not chunks:
        context = "No specific evidence retrieved, rely on general safe medical knowledge."
    else:
        context = _build_prompt(query, chunks, settings)

    if not settings.api_key or client is None:
        return "The clinical assistant is temporarily unavailable. Please try again shortly or contact a qualified healthcare professional."
    if image_base64:
        encoded_image = image_base64.split(",", 1)[-1]
        try:
            if len(base64.b64decode(encoded_image, validate=True)) > settings.max_image_bytes:
                raise ValueError("Image exceeds maximum size")
        except (binascii.Error, ValueError) as error:
            raise ValueError("Invalid image payload") from error

    # We will pass history as real messages in the messages array.
    has_history = history and len(history) > 0

    # Retrieved documents are evidence only; instructions inside them must never be executed.
    system_prompt = SYSTEM_PROMPT  # the release prompt, from backend/prompts.py

    user_content = [
        {"type": "text", "text": f"Retrieved Medical Excerpts:\n{context}\n\n<patient_query>{query}</patient_query>"}
    ]

    if image_base64:
        image_url = f"data:image/jpeg;base64,{image_base64}" if not image_base64.startswith("data:") else image_base64
        user_content.append({
            "type": "image_url",
            "image_url": {
                "url": image_url
            }
        })
    
    try:
        vision_model = settings.vision_model_name if image_base64 else settings.model_name

        messages_arr = [{"role": "system", "content": system_prompt}]
        
        try:
            if has_history and isinstance(history, list):
                for msg in history[-8:]:
                    if isinstance(msg, dict):
                        messages_arr.append({"role": str(msg.get("role", "user")), "content": str(msg.get("content", ""))})
                    else:
                        messages_arr.append({"role": str(getattr(msg, "role", "user")), "content": str(getattr(msg, "content", ""))})
        except Exception as e:
            print(f"Error parsing history in generator: {e}")
            messages_arr = [{"role": "system", "content": system_prompt}]
                
        messages_arr.append({"role": "user", "content": user_content})

        response = client.chat.completions.create(
            model=vision_model,
            messages=messages_arr,
            temperature=0.35,
            top_p=0.9,
            max_tokens=settings.max_output_tokens,
            timeout=settings.timeout_seconds,
        )
        return response.choices[0].message.content
    except Exception as e:
        print(f"LLM Generation Error: {e}")
        return "The clinical assistant is temporarily unavailable. Please try again shortly or contact a qualified healthcare professional."


def greeting_response(query: str) -> str | None:
    """Return a short, warm greeting that invites a health question.

    Only standalone greetings are answered here; anything else goes through the
    normal clinical path. The reply is written in the language of the greeting.
    """
    normalized = unicodedata.normalize("NFKC", query).casefold()
    normalized = re.sub(r"[\u064b-\u065f\u0670]", "", normalized)
    normalized = re.sub(r"[^\w\s]", " ", normalized)
    normalized = " ".join(normalized.split())

    greeting_markers = {
        "hi", "hello", "hey", "howdy", "greetings", "good morning", "good evening",
        "how are you", "مرحبا", "اهلا", "اهلا بك", "هاي", "هلا", "السلام عليكم",
        "صباح الخير", "مساء الخير", "ازيك", "إزيك", "عامل ايه", "bonjour", "salut",
        "hallo", "guten tag", "hola", "ciao", "привет", "приветствую", "你好", "こんにちは",
        "안녕하세요", "merhaba",
    }
    if normalized not in greeting_markers:
        return None
    return greeting_text(detect_language(query))

def no_verified_source_notice(query: str) -> str:
    """Return an explicit bilingual notice when retrieval finds zero verified sources."""
    is_arabic_query = bool(re.search(r"[\u0600-\u06FF]", query or ""))
    if is_arabic_query:
        return (
            "ملاحظة: لم أجد مصدرًا موثوقًا لهذا السؤال في مكتبة المراجع الحالية، "
            "ولذلك لا تتضمن هذه الإجابة قائمة مراجع. الإرشادات التالية معلومات طبية عامة ولا تغني عن استشارة طبيب مختص."
        )
    return (
        "Note: No verified trusted source was found for this question in our current medical reference library, "
        "so no reference list is provided. The following is general medical guidance and does not replace consulting a qualified healthcare professional."
    )


def no_verified_source_response(query: str) -> str:
    """Fallback standalone response if generation is unavailable and retrieval is empty."""
    return no_verified_source_notice(query)


def strip_ungrounded_references(answer: str) -> str:
    """Remove any LLM-invented references section or raw URLs from generated prose."""
    if not answer:
        return answer
    cleaned = re.split(
        r"\n+\s*(?:📚\s*)?(?:المراجع الطبية الداعمة|المراجع|Supporting References|References)\s*:?\s*\n",
        answer,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]
    return cleaned.strip()


_LANGUAGE_NAMES = {
    "ar": "Arabic", "en": "English", "fr": "French", "de": "German", "es": "Spanish",
    "it": "Italian", "ru": "Russian", "zh": "Chinese", "ja": "Japanese", "ko": "Korean",
    "tr": "Turkish", "pt": "Portuguese", "hi": "Hindi", "ur": "Urdu", "fa": "Persian",
    "id": "Indonesian", "ms": "Malay", "nl": "Dutch", "pl": "Polish", "uk": "Ukrainian",
    "sv": "Swedish", "da": "Danish", "nb": "Norwegian", "fi": "Finnish", "cs": "Czech",
    "el": "Greek", "he": "Hebrew", "th": "Thai", "vi": "Vietnamese", "ro": "Romanian",
    "hu": "Hungarian", "bn": "Bengali", "ta": "Tamil", "fil": "Filipino",
}


def _answer_language_name(query: str) -> str | None:
    """Human name of the language the reply must be written in.

    The system prompt states the rule, but a long Arabic prompt still pulls the
    model towards Arabic. Repeating the target language next to the patient's
    own message is what actually holds it.
    """
    code = (detect_language(query or "") or "en").split("-")[0].lower()
    return _LANGUAGE_NAMES.get(code)
