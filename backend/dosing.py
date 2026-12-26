"""Personal dosing guard.

Nuvira explains medicines; it must never tell one person how much of a drug to
take. The system prompt already forbids it, but a language model asked "my son
is 25 kg, how many ml?" reliably does the arithmetic anyway, so the rule is
enforced in code: when the question asks for a dose for a specific person and
the generated answer contains a calculated dose, the answer is replaced with a
safe one that carries no numbers.

Pure functions only: no model calls, so the behaviour is deterministic and can
be unit-tested without the AI provider.
"""

from __future__ import annotations

import re
import unicodedata

# A number with a dose unit: 200 mg, 6 ml, 1.25 مل, 2 حبة, 3 g ...
_DOSE_NUMBER = re.compile(
    r"(?<![\w.])(\d+(?:[.,]\d+)?)\s*"
    r"(?:mg|mgs|ml|mls|mcg|µg|ug|g|gram|grams|iu|units?|"
    r"مجم|ملجم|مغ|مل|جرام|غرام|جم|وحدة|وحدات|حبة|حبات|قرص|اقراص|أقراص|كبسولة|كبسولات|نقطة|قطرة|قطرات)"
    r"(?![\w])",
    re.IGNORECASE,
)

# A dose per kilogram is a calculation, never a general statement.
_PER_KG = re.compile(
    r"(per\s*kg|/\s*kg|per\s*kilogram|لكل\s*كيلو|للكيلو|لكل\s*كجم|كيلوجرام)",
    re.IGNORECASE,
)

# Wording that turns a number into "what this person should take".
_DIRECTIVE = re.compile(
    r"(give|giving|take|taking|administer|(?:needs?|requires?)\s+\d|recommended\s+(?:dose|amount)|"
    r"he\s+should|she\s+should|you\s+should|they\s+should|"
    r"your\s+dose|his\s+dose|her\s+dose|start\s+with|no\s+more\s+than|do\s+not\s+exceed|"
    r"عدم\s+تجاوز|دون\s+تجاوز|أقصى\s+جرعة|اقصى\s+جرعة|يحتاج|تحتاج|يأخذ|تأخذ|الجرعة\s+هي|"
    r"أعطيه|اعطيه|أعطيها|اعطيها|خد|خذ|الجرعة|جرعته|جرعتها|لازم\s+تاخد|لازم\s+تأخذ|"
    r"ما\s+تتجاوزش|لا\s+تتجاوز|ابدأ\s+بـ|تبدأ\s+بـ|يعطى|تُعطى|تعطى)",
    re.IGNORECASE,
)

# Computation wording that means the model did the maths for this person.
_COMPUTED = re.compile(
    r"(works?\s+out|comes?\s+to|equals|which\s+gives|that\s+is\s+about|approximately|about\s+\d|"
    r"roughly|calculated|calculation|weighing\s+\d|"
    r"for\s+(?:a|an|the|your|this)\s+(?:[\w.-]+\s+){0,4}?(?:child|kid|baby|infant|patient|person)\b|"
    r"احسب|نحسب|النتيجة|يساوي|يعادل|تقريبا|تقريباً|حوالي|الحد\s+الأدنى|الحد\s+الاقصى|الحد\s+الأقصى|وزن\s+\d)",
    re.IGNORECASE,
)

_DOSE_WORDS = re.compile(
    r"(dose|dosage|dosing|how\s+many\s+(?:mg|mgs|ml|mls|mcg|milliliters?|milligrams?|tablets?|pills?|drops?|teaspoons?)|"
    r"how\s+much\b|"
    r"جرعة|جرعته|جرعتها|كام\s+(?:مل|مجم|مغ|حبة|قرص|نقطة|قطرة)|"
    r"كم\s+(?:مل|مجم|مغ|حبة|قرص|نقطة|قطرة|الجرعة)|أد\s+إيه|اد\s+ايه|قد\s+إيه|قد\s+ايه)",
    re.IGNORECASE,
)

_PERSONAL = re.compile(
    r"((?:my|for\s+(?:a|an|my|the)|give\s+(?:a|an|my|the))\s+(?:[\w.-]+\s+){0,4}?(?:son|daughter|child|kid|baby|infant|toddler|mother|father|parent|wife|husband|mum|mom|dad|patient|person)\b|"
    r"my\s+\d+[-\s]*(?:year|yr)s?[-\s]*old|"
    r"\b\d+(?:[.,]\d+)?\s*(?:kg|kgs|kilograms?|lbs?|pounds?|months?\s+old|years?\s+old|yrs?\s+old)\b|"
    r"i\s+am\s+\d|i'm\s+\d|i\s+weigh|my\s+weight|he\s+weighs|she\s+weighs|for\s+me|"
    r"give\s+(?:him|her|them)|for\s+my\s+|"
    r"\d+(?:[.,]\d+)?\s*(?:كيلو|كجم|كغ|كيلوجرام|كيلوغرام|سنة|سنين|سنه|سنوات|شهور|أشهر|اشهر|شهر)|"
    r"لطفل|لرضيع|لمريض|عمره|عمرها|عمري|سنه\s+\d|سنها\s+\d|"
    r"ابني|بنتي|ابنتي|طفلي|ابويا|أبويا|امي|أمي|مراتي|جوزي|عندي\s+\d|وزنه|وزنها|وزني|"
    r"أنا\s+عندي|انا\s+عندي|لطفلي|لابني|لابنتي)",
    re.IGNORECASE,
)

_SAFE_ANSWER = {
    "ar": (
        "أنا مش هقدر أحسب لك جرعة لدواء معيّن، ولا أقول لك رقم تتناوله أنت أو طفلك — "
        "الجرعة بتتحدد بالوزن والسن والأدوية التانية وتركيز الشراب اللي في إيدك، وغلطة صغيرة في الرقم ممكن تبقى خطيرة.\n\n"
        "اللي تعمله ✅\n"
        "• اقرأ النشرة أو العلبة وشوف تركيز الدواء وعدد الملّيلترات المسموح بها حسب الوزن المكتوب عليها.\n"
        "• اسأل الصيدلي أو الطبيب وقلّه وزن الشخص وسنه وكل الأدوية اللي بياخدها، وهو يحدد الجرعة المناسبة.\n"
        "• استخدم السرنجة أو الكوب المرفق بالدواء، مش معلقة المطبخ.\n"
        "• لو الطفل أقل من 3 شهور، أو الحرارة مستمرة، أو فيه خمول أو رفض للرضاعة أو صعوبة تنفس، كشف فوراً.\n"
        "• لو بتاخد مسيل للدم زي الوارفارين أو ماريڤان، أو عندك مشكلة في الكلى، ما تاخدش مسكنات من نوع الإيبوبروفين قبل ما تسأل الطبيب.\n\n"
        "⚠️ دي معلومات صحية عامة وليست تشخيصاً ولا وصفة، والطبيب أو الصيدلي هو المرجع في الجرعة."
    ),
    "en": (
        "I can't work out a dose for you or for your child, and I won't give you a number to take — "
        "the right amount depends on weight, age, other medicines and the concentration of the product in front of you, "
        "and a small error in that number can be dangerous.\n\n"
        "What to do now ✅\n"
        "• Read the label or leaflet: it states the concentration and the amount allowed for that weight.\n"
        "• Ask a pharmacist or the prescriber, telling them the person's weight, age and every medicine they take.\n"
        "• Measure with the syringe or cup that comes with the medicine, not a kitchen spoon.\n"
        "• If a child is under 3 months, or the fever persists, or there is drowsiness, poor feeding or difficulty breathing, seek care now.\n"
        "• If you take a blood thinner such as warfarin, or you have kidney problems, do not start ibuprofen-type painkillers before asking a clinician.\n\n"
        "⚠️ This is general health information, not a diagnosis or a prescription; the prescriber or pharmacist decides the dose."
    ),
}

_SAFE_ANSWER_FALLBACK_LANGUAGES = ("fr", "de", "es", "it", "ru", "zh", "ja", "ko", "tr", "pt")


def _normalize(text: str) -> str:
    lowered = unicodedata.normalize("NFKC", text or "").lower()
    lowered = lowered.replace("\u202f", " ").replace("\xa0", " ")
    return re.sub(r"[\u064b-\u065f\u0670]", "", lowered)


def is_personal_dose_request(text: str) -> bool:
    """True when the question asks for a dose for a specific person."""
    haystack = _normalize(text)
    if not haystack.strip():
        return False
    return bool(_DOSE_WORDS.search(haystack)) and bool(_PERSONAL.search(haystack))


def _sentences(text: str) -> list[str]:
    return [part for part in re.split(r"(?<=[.!?؟\n])\s+", text or "") if part.strip()]


def contains_personal_dose(answer: str) -> bool:
    """True when an answer states a dose for this person rather than a general one."""
    for sentence in _sentences(_normalize(answer)):
        if not _DOSE_NUMBER.search(sentence):
            continue
        if _PER_KG.search(sentence) or _DIRECTIVE.search(sentence) or _COMPUTED.search(sentence):
            return True
    return False


def safe_dose_answer(language: str) -> str:
    """The replacement answer: no numbers, no personal dose, clear next steps."""
    code = (language or "en").split("-")[0].lower()
    if code in _SAFE_ANSWER:
        return _SAFE_ANSWER[code]
    if code in _SAFE_ANSWER_FALLBACK_LANGUAGES:
        # Keep the answer readable for the other supported UI languages.
        return _SAFE_ANSWER["en"]
    return _SAFE_ANSWER["en"]
