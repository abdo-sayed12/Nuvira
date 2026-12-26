"""Tests for conversational greetings, off-topic coding guard, and TTS payload validation."""

import os
import sys
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.api import TTSRequest, app
from backend.auth_middleware import UserIdentity, get_verified_user
from backend.generator import greeting_response
from backend.scope import classify_scope, detect_language, is_greeting


@pytest.mark.parametrize(
    "text,expected_fragment",
    [
        ("عامل اي", "الحمد لله"),
        ("عامل إيه", "الحمد لله"),
        ("عاملة ايه", "الحمد لله"),
        ("ازيك", "الحمد لله"),
        ("إزيك يا دكتور", "الحمد لله"),
        ("أخبارك إيه؟", "الحمد لله"),
        ("كيف حالك", "الحمد لله"),
        ("السلام عليكم ازيك", "الحمد لله"),
        ("اهلا عامل ايه", "الحمد لله"),
        ("how are you", "thank you for asking"),
        ("Hi, how are you doing?", "thank you for asking"),
        ("comment ça va", "très bien"),
        ("como estas", "Estoy muy bien"),
        ("wie geht es dir", "Mir geht es gut"),
        ("come stai", "Sto molto bene"),
        ("nasılsın", "İyiyim"),
        ("как дела", "У меня всё хорошо"),
    ],
)
def test_colloquial_and_multilingual_checkins_are_greetings(text: str, expected_fragment: str):
    assert is_greeting(text), f"Expected greeting for {text!r}"
    assert classify_scope(text) == "greeting"
    reply = greeting_response(text)
    assert reply
    assert expected_fragment in reply


def test_arabic_checkin_reply_is_warm_and_human():
    reply = greeting_response("عامل اي")
    assert reply is not None
    assert "الحمد لله" in reply
    assert "أخبارك" in reply or "عامل إيه" in reply
    assert "ألف سلامة" not in reply


@pytest.mark.parametrize(
    "medical_text",
    [
        "السلام عليكم عندي صداع من امبارح",
        "hello I have a fever and cough",
        "Hi how are you, my throat hurts since yesterday",
        "ازاي اعالج ارتفاع ضغط الدم؟",
        "كيف اتعامل مع الصداع النصفي؟",
        "عامل ايه عندي ألم في صدري",
    ],
)
def test_medical_questions_starting_with_greetings_are_not_intercepted(medical_text: str):
    assert not is_greeting(medical_text)
    assert classify_scope(medical_text) != "greeting"


def test_off_topic_coding_queries():
    assert classify_scope("Write Python code") == "off_topic"
    assert classify_scope("write javascript code for sorting") == "off_topic"
    assert classify_scope("What are symptoms of a python snake bite?") == "medical"


def test_chat_endpoint_greeting_and_off_topic_contracts():
    app.dependency_overrides[get_verified_user] = lambda: UserIdentity(
        user_id="test-greeting-user",
        email="greet@nuvira.local",
        email_verified=True,
    )
    client = TestClient(app)
    try:
        # 1. Colloquial Egyptian greeting bypasses clinical RAG template cleanly
        with patch("backend.api.generate_clinical_answer") as mock_gen:
            res = client.post("/api/chat", json={"message": "عامل اي"})
            assert res.status_code == 200
            body = res.json()
            assert body["risk_level"] == "normal"
            assert body["sources"] == []
            assert body["response_type"] == "greeting"
            assert "الحمد لله" in body["answer"]
            mock_gen.assert_not_called()

        # 2. English check-in
        res_en = client.post("/api/chat", json={"message": "Hi, how are you?"})
        assert res_en.status_code == 200
        body_en = res_en.json()
        assert body_en["response_type"] == "greeting"
        assert body_en["sources"] == []
        assert "doing well" in body_en["answer"].lower()

        # 3. Off-topic coding returns polite refusal with zero health citations
        res_code = client.post("/api/chat", json={"message": "Write Python code"})
        assert res_code.status_code == 200
        body_code = res_code.json()
        assert body_code["response_type"] == "off_topic"
        assert body_code["sources"] == []
        assert "health" in body_code["answer"].lower()
    finally:
        app.dependency_overrides.clear()


def test_tts_request_validation():
    req = TTSRequest(text="Hello", lang="en")
    assert req.text == "Hello"

    with pytest.raises(ValidationError):
        TTSRequest(text="", lang="en")

    with pytest.raises(ValidationError):
        TTSRequest(text="x" * 5001, lang="en")

    with pytest.raises(ValidationError):
        TTSRequest(text="Hello", lang="en", unexpected="field")


def test_strip_emergency_phone_examples_removes_fake_country_numbers():
    from backend.generator import strip_emergency_phone_examples

    dirty_ar = "يجب الاتصال فوراً بخدمات الطوارئ (مثلاً 999 في مصر) أو الذهاب إلى أقرب مستشفى. الضغط الطبيعي 120/80."
    cleaned_ar = strip_emergency_phone_examples(dirty_ar)
    assert "999" not in cleaned_ar
    assert "مصر" not in cleaned_ar
    assert "120/80" in cleaned_ar

    dirty_en = "If severe symptoms occur, call 911 or visit the ER (e.g., 911 or 999)."
    cleaned_en = strip_emergency_phone_examples(dirty_en)
    assert "911" not in cleaned_en
    assert "999" not in cleaned_en
    assert "local emergency services" in cleaned_en.lower()


def test_emergency_info_uses_vercel_country_header():
    client = TestClient(app)
    res_eg = client.get("/api/emergency-info", headers={"x-vercel-ip-country": "EG"})
    assert res_eg.status_code == 200
    assert res_eg.json()["number"] == "123"
    assert res_eg.json()["country_code"] == "EG"

    res_sa = client.get("/api/emergency-info", headers={"x-vercel-ip-country": "SA"})
    assert res_sa.status_code == 200
    assert res_sa.json()["number"] == "997"


def test_conversations_endpoint_requires_authentication():
    app.dependency_overrides.clear()
    client = TestClient(app)
    res = client.get("/api/conversations")
    assert res.status_code == 401
