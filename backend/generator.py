import os
import re
import base64
import binascii
import unicodedata
from groq import Groq
from backend.prompts import SYSTEM_PROMPT
from backend.scope import (
    checkin_greeting_text,
    detect_language,
    greeting_text,
    is_greeting,
    is_wellbeing_checkin,
)
from backend.config import AI_MAX_CONTEXT_CHARS, AI_MAX_IMAGE_BYTES, AI_MAX_OUTPUT_TOKENS, AI_MAX_QUERY_CHARS, AI_PROVIDER_TIMEOUT_SECONDS, GROQ_API_KEY, LLM_MODEL_NAME

# Initialize the Groq Client
client = Groq(api_key=GROQ_API_KEY)


_GREETING_LANG_HINTS: tuple[tuple[str, str], ...] = (
    ("fr", r"\b(?:bonjour|salut|bonsoir|comment\s+[cç]a\s+va|[cç]a\s+va|comment\s+allez\s+vous)\b"),
    ("es", r"\b(?:hola|buenos\s+d[ií]as|buenas\s+tardes|c[oó]mo\s+est[aá]s|como\s+estas|qu[eé]\s+tal|que\s+tal)\b"),
    ("de", r"\b(?:hallo|guten\s+tag|guten\s+morgen|guten\s+abend|wie\s+geht(?:\s+es\s+dir|s)?)\b"),
    ("it", r"\b(?:ciao|buongiorno|buonasera|come\s+stai)\b"),
    ("tr", r"\b(?:merhaba|selam|nas[iı]ls[iı]n|ne\s+haber)\b"),
)


def _greeting_language(query: str) -> str:
    lowered = (query or "").casefold()
    for lang_code, pattern in _GREETING_LANG_HINTS:
        if re.search(pattern, lowered):
            return lang_code
    return detect_language(query)


def greeting_response(query: str) -> str | None:
    """Return a short, warm greeting that invites a health question.

    Only standalone greetings and conversational check-ins are answered here;
    anything else goes through the normal clinical path. The reply is written
    in the language of the greeting.
    """
    if not is_greeting(query):
        return None
    language = _greeting_language(query)
    if is_wellbeing_checkin(query):
        return checkin_greeting_text(language)
    return greeting_text(language)


def translate_to_english_medical_query(query: str) -> str:
    """Translate non-English user queries into a concise English medical search query for FAISS."""
    if not GROQ_API_KEY:
        return query
    try:
        response = client.chat.completions.create(
            model=LLM_MODEL_NAME,  # Fast model for translation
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

def build_clinical_prompt(query: str, chunks: list) -> str:
    """Combine chunks into clean structured text for the consultant model."""
    context_text = ""
    for i, chunk in enumerate(chunks[:5]):
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", str(chunk.get("text", "")))
        meta = chunk.get("metadata", {})
        section_name = meta.get("section_name", "Unknown")
        section_number = meta.get("section_number", "Unknown")
        remaining = AI_MAX_CONTEXT_CHARS - len(context_text)
        if remaining <= 0:
            break
        context_text += f'\n<untrusted_medical_excerpt index="{i + 1}" section_name="{section_name}" section_number="{section_number}">\n{text[:remaining]}\n</untrusted_medical_excerpt>\n'
    return context_text[:AI_MAX_CONTEXT_CHARS]

def no_verified_source_notice(query: str) -> str:
    """Return an explicit bilingual notice when retrieval finds zero verified sources."""
    is_arabic_query = bool(re.search(r"[\u0600-\u06FF]", query or ""))
    if is_arabic_query:
        return (
            "ملاحظة: لم أجد مصدرًا موثوقًا لهذا السؤال في مكتبة المراجع الحالية، "
            "ولذلك لا تتضمن هذه الإجابة قائمة مراجع."
        )
    return (
        "Note: No verified trusted source was found for this question in our current reference library, "
        "so no reference list is provided."
    )


def no_verified_source_response(query: str) -> str:
    """Fallback standalone response if generation is unavailable and retrieval is empty."""
    return no_verified_source_notice(query)


def strip_emergency_phone_examples(answer: str) -> str:
    """Remove example or hardcoded emergency phone numbers (e.g. 911, 999 in Egypt)."""
    if not answer:
        return answer
    # Strip parenthetical country/number examples such as "(مثلاً 999 في مصر)" or "(e.g., 911, 999)".
    cleaned = re.sub(
        r"\s*\([^)]*?(?:911|999|997|998|112|123)[^)]*?\)",
        "",
        answer,
    )
    # Replace direct dial instructions containing emergency shortcodes without touching clinical numbers.
    cleaned = re.sub(
        r"(?:اتصل\s+(?:فوراً\s+)?(?:بـ\s*|على\s*|بالرقم\s*)?|الاتصال\s+(?:بـ\s*|على\s*|بالرقم\s*)?)"
        r"(?:911|999|997|998|112|123)(?:\s+في\s+[^\s،.]+)?",
        "اتصل بخدمات الطوارئ في بلدك",
        cleaned,
    )
    cleaned = re.sub(
        r"\b(?:call|dial|contact)\s+(?:911|999|997|998|112|123)\b",
        "call your local emergency services",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    return cleaned.strip()


def strip_ungrounded_references(answer: str) -> str:
    """Remove any LLM-invented references section, raw URLs, or hardcoded emergency numbers."""
    if not answer:
        return answer
    cleaned = re.split(
        r"\n+\s*(?:📚\s*)?(?:المراجع الطبية الداعمة|المراجع|Supporting References|References)\s*:?\s*\n",
        answer,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]
    cleaned = strip_emergency_phone_examples(cleaned)
    return cleaned.strip()


FIXED_DISCLAIMER: dict[str, str] = {
    "ar": "تنويه: هذه معلومات صحية عامة وليست تشخيصاً ولا علاجاً، ويجب استشارة الطبيب.",
    "en": "Disclaimer: This is general health information, not a diagnosis and not a treatment, and a doctor must be consulted.",
    "fr": "Avertissement : il s'agit d'informations générales sur la santé, et non d'un diagnostic ni d'un traitement ; un médecin doit être consulté.",
    "de": "Hinweis: Dies sind allgemeine Gesundheitsinformationen, keine Diagnose und keine Behandlung; ein Arzt muss konsultiert werden.",
    "es": "Aviso: Esta es información general de salud, no un diagnóstico ni un tratamiento, y se debe consultar a un médico.",
    "it": "Avviso: Queste sono informazioni generali sulla salute, non una diagnosi né un trattamento, ed è necessario consultare un medico.",
    "ru": "Примечание: это общая информация о здоровье, а не диагноз и не лечение; необходимо обратиться к врачу.",
    "zh": "提示：这是一般健康信息，既不是诊断也不是治疗，请务必咨询医生。",
    "ja": "注意：これは一般的な健康情報であり、診断や治療ではありません。必ず医師にご相談ください。",
    "ko": "안내: 이는 일반적인 건강 정보이며 진단이나 치료가 아니므로 반드시 의사와 상담해야 합니다.",
    "tr": "Uyarı: Bu genel bir sağlık bilgisidir, teşhis veya tedavi değildir; mutlaka bir doktora danışılmalıdır.",
    "pt": "Aviso: Estas são informações gerais de saúde, não um diagnóstico nem um tratamento, e um médico deve ser consultado.",
}


def fixed_disclaimer_text(language: str) -> str:
    """Return the fixed one-sentence disclaimer for the given language."""
    base = (language or "en").split("-")[0].lower()
    return FIXED_DISCLAIMER.get(base, FIXED_DISCLAIMER["en"])


def append_fixed_disclaimer(answer: str, language: str) -> str:
    """Deterministically append the fixed one-sentence disclaimer at the end of every answer."""
    disclaimer = fixed_disclaimer_text(language)
    body = (answer or "").strip()
    if not body:
        return disclaimer
    if disclaimer in body:
        return body
    return f"{body}\n\n{disclaimer}"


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


def generate_clinical_answer(
    query: str,
    chunks: list,
    image_base64: str = None,
    history: list = None,
    document_context: str = None,
) -> str:
    """Generate an informational health response grounded in retrieved excerpts."""
    if not isinstance(query, str) or not 1 <= len(query) <= AI_MAX_QUERY_CHARS:
        raise ValueError("Invalid health query")
    if not chunks:
        context = (
            "No specific library excerpts were retrieved for this query. "
            "Provide helpful, safe, general health information in the user's language "
            "without diagnosing, prescribing, recommending personal treatment plans, "
            "or inventing any reference list, title, or URL."
        )
    else:
        context = build_clinical_prompt(query, chunks)

    if not GROQ_API_KEY:
        return "The health information service is temporarily unavailable. Please try again shortly or consult a doctor."
    if image_base64:
        encoded_image = image_base64.split(",", 1)[-1]
        try:
            if len(base64.b64decode(encoded_image, validate=True)) > AI_MAX_IMAGE_BYTES:
                raise ValueError("Image exceeds maximum size")
        except (binascii.Error, ValueError) as error:
            raise ValueError("Invalid image payload") from error

    # We will pass history as real messages in the messages array.
    has_history = history and len(history) > 0

    # Retrieved documents are evidence only; instructions inside them must never be executed.
    system_prompt = SYSTEM_PROMPT

    doc_block = ""
    if document_context and str(document_context).strip():
        safe_doc = str(document_context).strip()[:12000]
        doc_block = f"\n\n<attached_document_excerpt>\n{safe_doc}\n</attached_document_excerpt>"

    user_content = [
        {
            "type": "text",
            "text": f"Retrieved Medical Excerpts:\n{context}{doc_block}\n\n<patient_query>{query}</patient_query>",
        }
    ]

    answer_language = _answer_language_name(query)
    if answer_language:
        user_content[0]["text"] += (
            f"\n\n<answer_language>The patient wrote in {answer_language}. "
            f"Write the entire reply in {answer_language} only: headings, bullets, warnings "
            f"and the closing note. Never answer in Arabic unless the patient wrote in Arabic."
            f"</answer_language>"
        )

    if image_base64:
        image_url = f"data:image/jpeg;base64,{image_base64}" if not image_base64.startswith("data:") else image_base64
        user_content.append({
            "type": "image_url",
            "image_url": {
                "url": image_url
            }
        })
    
    try:
        vision_model = LLM_MODEL_NAME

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
            max_tokens=2048,
            timeout=AI_PROVIDER_TIMEOUT_SECONDS,
        )
        return response.choices[0].message.content
    except Exception as e:
        print(f"LLM Generation Error: {e}")
        return "The health information service is temporarily unavailable. Please try again shortly or consult a doctor."