import re
from typing import Dict, List, Optional

# Medical Red Flags - High Precision Triage
RED_FLAGS = {
    "urgent": {
        "patterns": {
            "en": [
                r"\bchest\s+pain\b", r"\bheart\s+attack\b", r"\bdifficulty\s+breathing\b", r"\bshortness\s+of\s+breath\b",
                r"\bcannot\s+breathe\b", r"(?<!swimming\s)(?<!golf\s)(?<!heat\s)(?<!tennis\s)\bstroke\b", r"\bparalysis\b", r"\bfacial\s+droop\b", r"\bslurred\s+speech\b",
                r"\bunconscious\b", r"\bseizure\b", r"\bheavy\s+bleeding\b", r"\bsuicide\b", r"\bkill\s+myself\b",
                r"\bend\s+my\s+life\b", r"\boverdose\b", r"(?<!food\s)\bpoisoning\b", r"\banaphylaxis\b", r"\bsevere\s+allergic\s+reaction\b"
            ],
            "ar": [
                r"وجع[ةة]?\s+.*?(?:في\s+)?(?:الصدر|صدر)", r"أزمة\s+قلبية", r"مش\s+عارف\s+أتنفس", r"\bضيق\s+تنفس\b", r"جلطة",
                r"شلل", r"لساني\s+ثقيل", r"فقدان\s+وعي", r"تشنجات", r"نزيف\s+حاد", r"انتحار",
                r"أنهي\s+حياتي", r"جرعة\s+زائدة", r"تسمم(?!\s+غذائي)", r"حساسية\s+شديدة"
            ]
        },
        "guidance": {
            "en": "🚨 URGENT: Your symptoms may indicate a serious medical emergency. Please stop using this chat and call local emergency services or proceed to the nearest emergency room immediately.",
            "ar": "🚨 طوارئ: قد تشير أعراضك إلى حالة طبية طارئة خطيرة. يرجى التوقف عن استخدام هذه المحادثة والاتصال بخدمات الطوارئ فوراً أو التوجه إلى أقرب غرفة طوارئ."
        }
    },
    "caution": {
        "patterns": {
            "en": [
                r"\bfever\b", r"\bsevere\s+\w+\s+pain\b", r"\bvomiting\b", r"\bdiarrhea\b", r"\binfection\b", r"\bwound\b"
            ],
            "ar": [
                r"سخونية", r"حرارة\s+عالية", r"وجع\s+جامد", r"ترجيع", r"إسهال", r"عدوى", r"جرح"
            ]
        },
        "guidance": {
            "en": "⚠️ CAUTION: You are describing symptoms that require medical evaluation soon. If your symptoms worsen, seek immediate care.",
            "ar": "⚠️ تنبيه: أنت تصف أعراضاً تتطلب تقييماً طبياً في أقرب وقت. إذا ساءت الأعراض، اطلب الرعاية الفورية."
        }
    }
}

# Educational keywords that indicate informational queries
EDUCATIONAL_KEYWORDS = {
    "en": [
        r"\bwhat\s+is\b", r"\bwhat\s+are\b", r"\bcauses?\b", r"\bsymptoms?\b",
        r"\bhow\s+to\s+prevent\b", r"\bprevention\b", r"\bprevent\w*\b",
        r"\bis\s+it\s+normal\b", r"\bnormal\s+level\b", r"\bnormal\s+range\b",
        r"\bhow\s+much\b", r"\bwhat\s+does\b", r"\bwhat\s+type\b", r"\bwhat\s+kind\b",
        r"\bwhat\s+are\s+the\s+signs\b", r"\bwhat\s+are\s+the\s+symptoms\b",
        r"\binformation\b", r"\binformational\b", r"\btreatment\b", r"\bremedies\b"
    ],
    "ar": [
        r"ما\s+هو", r"ما\s+هي", r"أسباب", r"ما\s+هي\s+الأعراض", r"أعراض", r"ازاي\s+امنع", r"منع",
        r"علاج", r"معلومات", r"هل\s+هو", r"هل\s+هي", r"كيف\s+يمكن", r"كيف\s+نعالج"
    ]
}

# Negation patterns
NEGATION_PATTERNS = {
    "en": [
        r"\bno\s+", r"\bnot\s+", r"\bwithout\s+", r"\bnever\b", r"\bdenies\b",
        r"\bruled\s+out\b", r"\bnegative\s+for\b", r"\bnone\s+of\b", r"\bwithout\s+any\b"
    ],
    "ar": [
        r"مفيش", r"لا\s+يوجد", r"بدون", r"معنديش", r"مش\s+(?:عند|مع|في)", r"غير موجود", r"لا\s+(?:عند|مع|في)"
    ]
}

# Emergency indicators for first-person active emergencies
EMERGENCY_FIRST_PERSON_PATTERNS = {
    "en": [
        r"\bi\s+am\s+having\b", r"\bi\s+have\s+\w+\s+and\b", r"\bi\s+(?:am\s+)?(?:have|am)\s+(?:feeling\s+)?\w+",
        r"\bi\s+(?:am\s+)?(?:feel\s+|feeling\s+)\w+", r"\bright\s+now\b", r"\bcurrently\b", r"\bcurrently\s+having\b",
        r"\bcurrently\s+have\b", r"\bI'm\s+(?:having|feeling)\b", r"\bI\'m\s+(?:having|feeling)\b"
    ],
    "ar": [
        r"حاسس", r"عندي", r"دلوقتي", r"حاسس\s+بـ", r"عندي\s+حالياً", r"عندي\s+الان", r"حاسس\s+الان"
    ]
}

def _detect_language(query: str) -> str:
    """Detect primary language of query - Arabic if dominant, else English or auto."""
    arabic_chars = re.findall(r"[؀-ۿݐ-ݿࢠ-ࣿ]", query)
    english_chars = re.findall(r"[a-zA-Z]", query)
    total_chars = len(arabic_chars) + len(english_chars)

    if total_chars == 0:
        return "en"

    arabic_ratio = len(arabic_chars) / total_chars
    # Arabic dominant if > 40% Arabic characters (handles mixed script better)
    if arabic_ratio > 0.4:
        return "ar"
    return "en"

def _contains_negation(query_lower: str, lang: str) -> bool:
    """Check if query contains negation patterns that would prevent urgent classification."""
    for pattern in NEGATION_PATTERNS.get(lang, []):
        if re.search(pattern, query_lower):
            return True
    return False

def _contains_educational_intent(query_lower: str, lang: str) -> bool:
    """Check if query is educational/informational in nature."""
    for pattern in EDUCATIONAL_KEYWORDS.get(lang, []):
        if re.search(pattern, query_lower):
            return True
    return False

def _contains_emergency_first_person(query_lower: str, lang: str) -> bool:
    """Check if query indicates first-person active emergency."""
    for pattern in EMERGENCY_FIRST_PERSON_PATTERNS.get(lang, []):
        if re.search(pattern, query_lower):
            return True
    return False

def _pattern_matches(pattern: str, query_lower: str) -> bool:
    """Check if pattern matches query."""
    try:
        return re.search(pattern, query_lower) is not None
    except re.error:
        return False

def _has_language_ambiguity(query_lower: str) -> bool:
    """Check if query contains mixed English/Arabic patterns that create ambiguity."""
    has_arabic = bool(re.search(r"[؀-ۿݐ-ݿࢠ-ࣿ]", query_lower))
    has_english = bool(re.search(r"[a-zA-Z]", query_lower))
    if has_arabic and has_english:
        return True
    return False

def detect_risk_level(query: str) -> Dict[str, any]:
    """
    Deterministic triage classifier for medical queries.
    Returns risk_level and guidance.
    """
    query_lower = query.lower()
    detected_lang = _detect_language(query)

    # Check Urgent first
    for lang_key in ("ar", "en") if detected_lang == "ar" else ("en", "ar"):
        for pattern in RED_FLAGS["urgent"]["patterns"][lang_key]:
            if _pattern_matches(pattern, query_lower):
                # Skip if negated
                if _contains_negation(query_lower, lang_key):
                    continue

                # Skip educational intent unless there's emergency first-person
                if _contains_educational_intent(query_lower, lang_key) and not _contains_emergency_first_person(query_lower, lang_key):
                    continue

                # Language mismatch check for mixed script queries
                if _has_language_ambiguity(query_lower):
                    # Only classify as urgent if language matches detected language
                    if lang_key != detected_lang:
                        continue

                return {
                    "risk_level": "urgent",
                    "guidance": RED_FLAGS["urgent"]["guidance"][lang_key],
                    "action_required": True
                }

    # Check Caution
    for lang_key in ("ar", "en") if detected_lang == "ar" else ("en", "ar"):
        for pattern in RED_FLAGS["caution"]["patterns"][lang_key]:
            if _pattern_matches(pattern, query_lower):
                # Skip if negated
                if _contains_negation(query_lower, lang_key):
                    continue

                # Skip educational intent unless there's emergency first-person
                if _contains_educational_intent(query_lower, lang_key) and not _contains_emergency_first_person(query_lower, lang_key):
                    continue

                return {
                    "risk_level": "caution",
                    "guidance": RED_FLAGS["caution"]["guidance"][lang_key],
                    "action_required": False
                }

    return {
        "risk_level": "normal",
        "guidance": None,
        "action_required": False
    }
