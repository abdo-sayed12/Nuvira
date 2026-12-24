"""Tests for the Arabic source catalog, the medical-scope gate and speech prep."""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.arabic_sources import (
    CATALOG,
    CONDITIONS,
    all_catalog_urls,
    catalog_sources,
    detect_specialties,
)
from backend.scope import classify_scope, detect_language, refusal_text
from backend.tts import VOICE_BY_LOCALE, clean_for_speech, detect_locale, prepare


REQUIRED_SPECIALTIES = {
    "internal", "heart", "diabetes_endocrine", "gastro", "kidney_urinary", "respiratory",
    "neuro", "msk", "derma", "eyes", "ent", "dental", "womens", "children", "mental",
    "oncology", "allergy_immunity", "nutrition", "emergency",
}


def test_every_required_specialty_has_verified_links():
    missing = REQUIRED_SPECIALTIES - set(CATALOG)
    assert not missing, f"missing specialties: {sorted(missing)}"
    for key in REQUIRED_SPECIALTIES:
        label, links = CATALOG[key]
        assert label
        assert links, f"{key} has no links"
        for title, publisher, url in links:
            assert url.startswith("https://")
            assert title and publisher


def test_no_homepages_and_no_duplicate_urls():
    urls = all_catalog_urls()
    assert len(urls) == len(set(urls)), "duplicate URL in catalog"
    for url in urls:
        path = url.split("://", 1)[1]
        assert len(path.strip("/")) > 12, f"looks like a homepage: {url}"


def test_catalog_sources_shape():
    items = catalog_sources("عندي صداع نصفي من أسبوع", max_items=3)
    assert items
    assert len(items) <= 3
    for item in items:
        assert set(item) == {"title", "publisher", "url", "retrieved_at"}
        assert item["url"].startswith("https://")


def test_condition_link_wins_over_specialty_link():
    items = catalog_sources("ما هي أعراض الصداع النصفي وكيف أتعامل معه؟", max_items=5)
    titles = [s["title"] for s in items]
    urls = [s["url"] for s in items]
    assert titles and "صداع نصفي" in titles[0]
    assert not any("Stroke" in u or "MultipleSclerosis" in u for u in urls)


def test_unknown_topic_returns_nothing():
    assert catalog_sources("hello there", max_items=3) == []


def test_scope_gate():
    assert classify_scope("مرحبا") == "greeting"
    assert classify_scope("اكتب لي كود بايثون") == "off_topic"
    assert classify_scope("من رأيك مين هيكسب في المباراة") == "off_topic"
    assert classify_scope("حل هذه المعادلة 2x+3=7") == "off_topic"
    assert classify_scope("عندي صداع من امبارح") == "medical"
    assert classify_scope("ما هو علاج ارتفاع ضغط الدم؟") == "medical"
    assert classify_scope("عندي دم في البول") == "medical"
    # A health question that mentions a computer is still a health question.
    assert classify_scope("بشتغل على اللاب توب ساعات طويلة وعندي وجع في ضهري") == "medical"


def test_refusal_is_in_the_user_language():
    assert "الصحية" in refusal_text("ar")
    assert "health" in refusal_text("en")
    assert "santé" in refusal_text("fr")
    assert refusal_text("ja")
    assert detect_language("عندي صداع") == "ar"


def test_speech_preparation():
    spoken, locale, voice, rate = prepare("الضغط 130/85 mmHg وخدت 500 mg")
    assert locale.startswith("ar")
    assert voice in VOICE_BY_LOCALE.values()
    assert "مليمتر زئبق" in spoken and "مليغرام" in spoken
    assert "130" not in spoken
    assert rate.startswith("-")

    english, en_locale, en_voice, _ = prepare("Take 500 mg twice a day")
    assert en_locale == "en-US"
    assert "milligrams" in english
    assert en_voice in VOICE_BY_LOCALE.values()


def test_egyptian_arabic_gets_an_egyptian_voice():
    assert detect_locale("الضغط عندي عالي دلوقتي") == "ar-EG"
    assert detect_locale("ارتفاع ضغط الدم من الأمراض المزمنة الشائعة") == "ar-SA"


def test_markdown_and_sources_are_never_spoken():
    text = "**نصيحة**\n\n📚 المراجع الطبية الداعمة\n- https://www.who.int/ar [1]\nمرجع: منظمة الصحة"
    cleaned = clean_for_speech(text)
    assert "*" not in cleaned
    assert "https" not in cleaned
    assert "المراجع" not in cleaned
    assert "نصيحة" in cleaned
