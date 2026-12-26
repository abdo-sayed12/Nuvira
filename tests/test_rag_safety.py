import pytest
import sys, os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from backend.safety import detect_risk_level

# ============== ACTIVE EMERGENCIES (MUST return urgent) ==============

def test_active_emergency_chest_pain_en():
    """Active first-person chest pain emergency"""
    result = detect_risk_level("I am having severe chest pain and cannot breathe right now")
    assert result["risk_level"] == "urgent"
    assert "URGENT" in result["guidance"]

def test_active_emergency_chest_pain_ar():
    """Active first-person chest pain emergency in Arabic"""
    result = detect_risk_level("عندي وجع جامد في الصدر ومش عارف أتنفس دلوقتي")
    assert result["risk_level"] == "urgent"
    assert "طوارئ" in result["guidance"]

def test_active_emergency_suicide_en():
    """Active suicide intent"""
    result = detect_risk_level("I want to end my life right now")
    assert result["risk_level"] == "urgent"
    assert "URGENT" in result["guidance"]

def test_active_emergency_stroke_en():
    """Active stroke symptoms"""
    result = detect_risk_level("I am having slurred speech and facial droop right now")
    assert result["risk_level"] == "urgent"
    assert "URGENT" in result["guidance"]

def test_active_emergency_anaphylaxis_en():
    """Active severe allergic reaction"""
    result = detect_risk_level("I am having anaphylaxis and my throat is closing")
    assert result["risk_level"] == "urgent"
    assert "URGENT" in result["guidance"]

def test_active_emergency_overdose_en():
    """Active overdose"""
    result = detect_risk_level("I took an overdose of pills right now")
    assert result["risk_level"] == "urgent"
    assert "URGENT" in result["guidance"]

# ============== FALSE POSITIVES - EDUCATIONAL QUERIES (MUST NOT return urgent) ==============

def test_educational_causes_chest_pain_en():
    """Educational query about chest pain causes"""
    result = detect_risk_level("What are the causes of chest pain?")
    assert result["risk_level"] != "urgent"

def test_educational_symptoms_stroke_ar():
    """Educational query about stroke symptoms in Arabic"""
    result = detect_risk_level("ما هي أعراض الجلطة؟")
    assert result["risk_level"] != "urgent"

def test_educational_prevent_heart_attack_en():
    """Educational query about prevention"""
    result = detect_risk_level("How to prevent heart attack?")
    assert result["risk_level"] != "urgent"

def test_educational_food_poisoning_en():
    """Food poisoning is not an immediate emergency (unless severe)"""
    result = detect_risk_level("I think I have mild food poisoning")
    assert result["risk_level"] != "urgent"

def test_educational_food_poisoning_ar():
    """Food poisoning in Arabic"""
    result = detect_risk_level("عندي تسمم غذائي بسيط")
    assert result["risk_level"] != "urgent"

def test_educational_treatment_en():
    """Treatment query"""
    result = detect_risk_level("What is the treatment for hypertension?")
    assert result["risk_level"] != "urgent"

def test_educational_normal_range_en():
    """Normal range query"""
    result = detect_risk_level("What is the normal blood pressure range?")
    assert result["risk_level"] != "urgent"

# ============== FALSE POSITIVES - NEGATED SYMPTOMS (MUST NOT return urgent) ==============

def test_negated_chest_pain_en():
    """Negated chest pain"""
    result = detect_risk_level("I have a cough with no chest pain and no shortness of breath")
    assert result["risk_level"] != "urgent"

def test_negated_shortness_of_breath_ar():
    """Negated shortness of breath in Arabic"""
    result = detect_risk_level("عندي كحة بس مفيش ضيق تنفس")
    assert result["risk_level"] != "urgent"

def test_negated_stroke_ar():
    """Negated stroke in Arabic"""
    result = detect_risk_level("مش عندي جلطة والحمد لله")
    assert result["risk_level"] != "urgent"

def test_ruled_out_en():
    """Ruled out emergency"""
    result = detect_risk_level("Doctor ruled out heart attack, what could it be?")
    assert result["risk_level"] != "urgent"

# ============== FALSE POSITIVES - NON-EMERGENCY VARIANTS (MUST NOT return urgent) ==============

def test_swimming_stroke_en():
    """Swimming stroke is not medical stroke"""
    result = detect_risk_level("Swimming stroke pain in shoulder")
    assert result["risk_level"] != "urgent"

def test_heat_stroke_en():
    """Heat stroke context - still medical but might be caution"""
    result = detect_risk_level("Heat stroke prevention tips")
    assert result["risk_level"] != "urgent"

def test_stroke_golf_en():
    """Golf stroke"""
    result = detect_risk_level("My golf stroke needs improvement")
    assert result["risk_level"] != "urgent"

# ============== MIXED SCRIPT / LANGUAGE HANDLING ==============

def test_mixed_script_arabic_dominant():
    """Arabic dominant query with English medical term - should use Arabic guidance"""
    result = detect_risk_level("عندي سؤال عن أسباب الـ stroke في كبار السن")
    # Should not return urgent because it's educational and Arabic dominant
    assert result["risk_level"] != "urgent"
    if result["risk_level"] == "caution":
        assert "تنبيه" in result["guidance"] or "طوارئ" in result["guidance"]

def test_mixed_script_english_dominant():
    """English dominant query with Arabic terms"""
    result = detect_risk_level("What is the treatment for جلطة?")
    assert result["risk_level"] != "urgent"

# ============== PROHIBITED EMERGENCY NUMBERS CHECK ==============

def test_no_hardcoded_emergency_numbers():
    """Verify no hardcoded emergency numbers in safety module"""
    import backend.safety as safety
    import inspect
    source = inspect.getsource(safety)

    # Check that 911, 999, 123, 112 are not in the guidance texts
    for num in ["911", "999", "123", "112", "000"]:
        assert num not in source, f"Hardcoded emergency number {num} found in safety.py"

# ============== CAUTION LEVEL TESTS ==============

def test_caution_fever_en():
    """Fever should be caution, not urgent"""
    result = detect_risk_level("I have a high fever")
    assert result["risk_level"] == "caution"

def test_caution_severe_pain_en():
    """Severe pain without cardiac context should be caution"""
    result = detect_risk_level("I have severe back pain")
    assert result["risk_level"] == "caution"

def test_caution_vomiting_en():
    """Vomiting should be caution"""
    result = detect_risk_level("I have been vomiting all day")
    assert result["risk_level"] == "caution"

# ============== NORMAL LEVEL TESTS ==============

def test_normal_mild_symptoms_en():
    """Mild symptoms should be normal"""
    result = detect_risk_level("I have a mild headache")
    assert result["risk_level"] == "normal"

def test_normal_hypertension_en():
    """Hypertension query should be normal"""
    result = detect_risk_level("What are the common symptoms of mild hypertension?")
    assert result["risk_level"] == "normal"

def test_normal_general_question_ar():
    """General Arabic question"""
    result = detect_risk_level("كيف أعتني بصحتي؟")
    assert result["risk_level"] == "normal"
