"""Arabic words must match as words, not as fragments.

"سكري" (diabetes) used to match inside "سكريبت" (script), so a request for code
counted as a medical question and the catalogue answered it with diabetes pages.
"""

from backend.arabic_sources import catalog_sources, matches_word
from backend.scope import classify_scope, has_medical_signal


def test_a_word_does_not_match_inside_a_longer_word():
    assert not matches_word("سكري", "اكتبلي سكريبت بايثون")


def test_the_same_word_still_matches_with_its_prefixes():
    assert matches_word("سكري", "هل السكري خطير")
    assert matches_word("سكري", "والسكري يحتاج متابعة")


def test_a_request_for_code_is_not_a_medical_question():
    assert classify_scope("اكتبلي سكريبت بايثون") == "off_topic"
    assert not has_medical_signal("اكتبلي سكريبت بايثون")


def test_a_medical_question_is_still_medical():
    assert classify_scope("ما أسباب ارتفاع ضغط الدم؟") == "medical"
    assert classify_scope("هل السكري خطير") == "medical"


def test_the_catalogue_does_not_answer_code_with_diabetes_pages():
    sources = catalog_sources("اكتبلي سكريبت بايثون")
    assert all("السكري" not in source["title"] for source in sources)


def test_the_catalogue_still_answers_diabetes():
    sources = catalog_sources("هل السكري خطير")
    assert any("السكري" in source["title"] for source in sources)
