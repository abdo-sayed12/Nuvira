"""Medical-scope gate for Nuvira.

Nuvira answers health and medical questions only. This module keeps the check
deterministic and conservative: a message is treated as off-topic only when it
carries a clear off-topic request and no health wording at all, so a real
symptom question is never refused because it mentions a computer or a match.
"""

from __future__ import annotations

import re
import unicodedata

from backend.arabic_sources import KEYWORDS, matches_word

# ---------------------------------------------------------------- languages

_SCRIPTS = (
    (r"[\u0600-\u06FF]", "ar"),
    (r"[\u0400-\u04FF]", "ru"),
    (r"[\u4E00-\u9FFF]", "zh"),
    (r"[\u3040-\u30FF]", "ja"),
    (r"[\uAC00-\uD7AF]", "ko"),
    (r"[\u0590-\u05FF]", "he"),
    (r"[\u0E00-\u0E7F]", "th"),
    (r"[\u0900-\u097F]", "hi"),
)


def detect_language(text: str) -> str:
    """Best-effort language code for a user message (defaults to English)."""
    if not text:
        return "en"
    for pattern, code in _SCRIPTS:
        if len(re.findall(pattern, text)) >= 2:
            if code == "ar":
                return "ar"
            return code
    if re.search(r"[A-Za-z]", text):
        try:
            from langdetect import detect as _detect

            return _detect(text) or "en"
        except Exception:
            return "en"
    return "en"


# ------------------------------------------------------------- medical signal

_MEDICAL_WORDS = {
    "الم", "ألم", "وجع", "صداع", "دوخة", "حرارة", "سخونية", "سعال", "كحة", "تنفس", "ضيق",
    "قلب", "سكر", "ضغط", "دواء", "علاج", "تحليل", "دم", "كلى", "كبد", "جلد", "عين", "سن",
    "حمل", "طفل", "اكتئاب", "قلق", "سرطان", "حساسية", "تغذية", "وزن", "تعب", "ارهاق", "إرهاق",
    "معدة", "قولون", "ظهر", "رقبة", "مفصل", "عصب", "حصوة", "التهاب", "عدوى", "جرح", "نزيف",
    "أعراض", "اعراض", "تشخيص", "طبيب", "مستشفى", "صحة", "مرض", "حبوب", "فيتامين", "مناعة",
    "symptom", "symptoms", "pain", "ache", "fever", "cough", "breath", "doctor", "hospital",
    "medicine", "medication", "treatment", "diagnosis", "disease", "infection", "blood",
    "health", "medical", "allergy", "pregnant", "pregnancy", "surgery", "test", "scan",
    "vitamin", "diet", "weight", "therapy", "clinic", "nurse", "pharmacy", "dose", "injury",
}

_MEDICAL_SPECIALTY_WORDS = {word for words in KEYWORDS.values() for word in words}


def _normalize(text: str) -> str:
    lowered = unicodedata.normalize("NFKC", text or "").lower()
    lowered = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", lowered)
    lowered = re.sub(r"[إأآ]", "ا", lowered)
    return lowered.replace("ى", "ي").replace("ة", "ه")


def has_medical_signal(text: str) -> bool:
    haystack = _normalize(text)
    if not haystack:
        return False
    for word in _MEDICAL_WORDS | _MEDICAL_SPECIALTY_WORDS:
        needle = _normalize(word)
        if needle and matches_word(needle, haystack):
            return True
    return False


# --------------------------------------------------------------- off-topic

# Each entry is a category with the phrases that mark an explicit request for
# something outside health. Kept narrow on purpose.
_OFF_TOPIC: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("coding", (
        "اكتب كود", "كود برمجه", "كود برمجة", "برمجه", "برمجة", "بايثون", "جافا", "جافاسكريبت",
        "html", "css", "react", "sql", "دالة", "خطا في الكود", "خطأ في الكود", "سكربت", "برنامج كمبيوتر",
        "write code", "code for", "python script", "javascript", "debug", "programming", "function that",
        "compile", "api endpoint", "regex", "git commit", "html page", "css style",
    )),
    ("homework", (
        "واجب", "حل المساله", "حل المسألة", "معادله", "معادلة", "رياضيات", "تكامل", "مشتقه", "مشتقة",
        "امتحان", "مذاكره", "مذاكرة", "تلخيص كتاب", "بحث مدرسي", "مقال", "اكتب لي موضوع",
        "homework", "solve for x", "equation", "math problem", "calculus", "derivative", "integral",
        "write my essay", "essay about", "summarize this book", "exam questions",
    )),
    ("politics", (
        "انتخابات", "رئيس الجمهوريه", "رئيس الجمهورية", "الحكومه", "الحكومة", "سياسه", "سياسة",
        "حرب", "ديكتاتور", "احزاب", "أحزاب", "برلمان",
        "election", "politics", "political", "president", "government policy", "war in", "parliament",
    )),
    ("money", (
        "بيتكوين", "تداول", "اسهم", "أسهم", "فوركس", "عملات رقميه", "عملات رقمية", "ربح من الانترنت",
        "bitcoin", "crypto", "forex", "stock market", "invest in", "trading strategy", "lottery",
    )),
    ("entertainment", (
        "اغنيه", "أغنية", "فيلم", "مسلسل", "مباراه", "مباراة", "كوره القدم", "كرة القدم", "لاعب",
        "نتايج المباريات", "قصة", "روايه", "رواية",
        "movie", "song", "lyrics", "netflix", "football match", "match score", "video game",
        "write a story", "poem",
    )),
    ("travel_tasks", (
        "تذكره طيران", "تذكرة طيران", "فيزا", "حجز فندق", "تاشيره", "تأشيرة",
        "flight ticket", "visa application", "book a hotel", "itinerary for my trip",
    )),
    ("chit_chat", (
        "قولي نكته", "نكته", "نكتة", "امنيه", "أمنية", "بتحب ايه", "مين انت", "انت مين",
        "tell me a joke", "joke", "who are you", "are you real", "sing a song", "tell me a story",
    )),
)

# Greetings and pleasantries are allowed; they get a warm answer, not a refusal.
_GREETING_PATTERNS = (
    r"^(hi|hello|hey|hiya|good morning|good evening|salam|assalam|مرحبا|مرحبًا|السلام عليكم|اهلا|أهلا|هاي|هلا|صباح الخير|مساء الخير)[\s!.,؟?]*$",
)


def is_greeting(text: str) -> bool:
    normalized = _normalize(text).strip()
    return any(re.match(pattern, normalized) for pattern in _GREETING_PATTERNS)


def classify_scope(text: str) -> str:
    """Return 'greeting', 'medical', 'off_topic' or 'unclear'."""
    if not text or not text.strip():
        return "unclear"
    if is_greeting(text):
        return "greeting"
    haystack = _normalize(text)
    off_topic_hit = False
    for _category, phrases in _OFF_TOPIC:
        for phrase in phrases:
            needle = _normalize(phrase)
            if needle and matches_word(needle, haystack):
                off_topic_hit = True
                break
        if off_topic_hit:
            break
    if off_topic_hit and not has_medical_signal(text):
        return "off_topic"
    if has_medical_signal(text):
        return "medical"
    return "unclear"


# --------------------------------------------------------------- reply copy

REFUSAL: dict[str, str] = {
    "ar": (
        "أنا هنا للمعلومات الصحية فقط، ومش هقدر أساعدك في الموضوع ده. "
        "لو عندك أي سؤال عن أعراض أو دواء أو تحليل أو أي حاجة تخص صحتك، اسألني وأنا معاك. "
        "ولو الموضوع محتاج رأي متخصص، ياريت تكشف عند طبيب."
    ),
    "en": (
        "I'm here for health questions only, so I can't help with that one. "
        "If you have a question about symptoms, a medicine, a test result or anything about your health, ask me and I'll help. "
        "And if it needs a professional opinion, please see a doctor."
    ),
    "fr": (
        "Je suis là uniquement pour les questions de santé, je ne peux donc pas vous aider sur ce sujet. "
        "Si vous avez une question sur des symptômes, un médicament ou un bilan de santé, posez-la moi. "
        "Et si cela demande un avis médical, consultez un médecin."
    ),
    "de": (
        "Ich bin nur für Gesundheitsfragen da, dabei kann ich Ihnen leider nicht helfen. "
        "Wenn Sie eine Frage zu Symptomen, einem Medikament oder einem Befund haben, fragen Sie mich gern. "
        "Und wenn es eine ärztliche Einschätzung braucht, wenden Sie sich bitte an eine Ärztin oder einen Arzt."
    ),
    "es": (
        "Estoy aquí solo para temas de salud, así que en eso no puedo ayudarte. "
        "Si tienes una pregunta sobre síntomas, un medicamento o un análisis, dímela y te ayudo. "
        "Y si necesita la opinión de un profesional, consulta con un médico."
    ),
    "it": (
        "Sono qui solo per i temi di salute, quindi su questo non posso aiutarti. "
        "Se hai una domanda su sintomi, farmaci o esami, scrivimela e ti aiuto. "
        "E se serve il parere di un professionista, rivolgiti a un medico."
    ),
    "ru": (
        "Я отвечаю только на вопросы о здоровье, поэтому здесь помочь не смогу. "
        "Если у вас есть вопрос о симптомах, лекарстве или анализах, спрашивайте. "
        "А если нужен совет специалиста, обратитесь к врачу."
    ),
    "zh": (
        "我只回答健康相关的问题，这个问题我帮不上忙。"
        "如果你有关于症状、用药或检查结果的问题，随时问我。"
        "如果需要专业意见，请咨询医生。"
    ),
    "ja": (
        "健康に関するご質問だけをお答えしていますので、この話題はお手伝いできません。"
        "症状やお薬、検査結果についてのご質問があれば、どうぞお聞きください。"
        "専門的な判断が必要な場合は、医師にご相談ください。"
    ),
    "ko": (
        "저는 건강 관련 질문만 도와드릴 수 있어서 이 주제는 도와드리기 어렵습니다. "
        "증상, 약, 검사 결과에 대해 궁금한 점이 있으면 물어봐 주세요. "
        "전문적인 판단이 필요하면 의사와 상담하시길 권합니다."
    ),
    "tr": (
        "Yalnızca sağlık sorularına yardımcı olabiliyorum, bu konuda yardımcı olamam. "
        "Belirtiler, ilaçlar veya tahlil sonuçlarıyla ilgili bir sorunuz varsa sorun. "
        "Uzman görüşü gerekiyorsa lütfen bir doktora başvurun."
    ),
}

GREETING: dict[str, str] = {
    "ar": "أهلاً بيك 🩺 أنا معاك في أي سؤال عن صحتك، من أعراض بسيطة لحد فهم تحليل أو دواء. قولي إيه اللي مضايقك؟",
    "en": "Hi, good to see you 🩺 Ask me anything about your health, from a small symptom to understanding a test result or a medicine. What's going on?",
    "fr": "Bonjour 🩺 Posez-moi vos questions de santé, d'un symptôme léger à la compréhension d'un bilan ou d'un médicament. Qu'est-ce qui vous préoccupe ?",
    "de": "Hallo 🩺 Fragen Sie mich alles rund um Ihre Gesundheit, von einem kleinen Symptom bis zu einem Befund oder Medikament. Was beschäftigt Sie?",
    "es": "Hola 🩺 Pregúntame lo que quieras sobre tu salud, desde un síntoma leve hasta entender un análisis o un medicamento. ¿Qué te pasa?",
    "it": "Ciao 🩺 Chiedimi quello che vuoi sulla tua salute, da un sintomo leggero a come leggere un esame o un farmaco. Cosa ti preoccupa?",
    "ru": "Здравствуйте 🩺 Спрашивайте о здоровье: от небольшого симптома до расшифровки анализов или лекарства. Что вас беспокоит?",
    "zh": "你好 🩺 关于健康的问题都可以问我，从轻微症状到看懂检查结果或药物。你哪里不舒服？",
    "ja": "こんにちは 🩺 健康について何でも聞いてください。軽い症状から検査結果やお薬のことまで。どこが気になりますか？",
    "ko": "안녕하세요 🩺 가벼운 증상부터 검사 결과, 약에 이르기까지 건강에 대해 무엇이든 물어보세요. 어디가 불편하세요?",
    "tr": "Merhaba 🩺 Sağlığınızla ilgili her şeyi sorabilirsiniz; hafif bir belirtiden tahlil sonucuna ya da ilaca kadar. Sizi ne rahatsız ediyor?",
}


def _pick(table: dict[str, str], language: str) -> str:
    base = (language or "en").split("-")[0].lower()
    return table.get(base, table["en"])


def refusal_text(language: str) -> str:
    return _pick(REFUSAL, language)


def greeting_text(language: str) -> str:
    return _pick(GREETING, language)
