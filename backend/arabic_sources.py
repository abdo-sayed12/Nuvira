"""Curated catalog of official Arabic-language health sources with deep links.

Every URL in this catalog was fetched and checked by hand on 2026-12-23:
  * HTTP 200 (no redirect to a homepage, no 404, no search-results page)
  * the page itself is in Arabic
  * the page is about that specific topic (title recorded next to each link)

The catalog is the only place Arabic citations come from. The language model is
never asked to invent a reference: it explains, and the API attaches links from
here so every citation opens the exact Arabic page for the topic.
"""

from __future__ import annotations

import re
import urllib.parse
from datetime import datetime, timezone
from typing import Iterable

VERIFIED_ON = "2026-12-23"

WHO = "منظمة الصحة العالمية"
MOH_SA = "وزارة الصحة السعودية"
MSD = "دليل MSD الطبي (بالعربية)"
MAYO = "مايو كلينك (بالعربية)"

_MSD_BASE = "https://www.msdmanuals.com/ar/home/"


def _msd(path: str) -> str:
    """Percent-encode an Arabic MSD path exactly the way the site links it."""
    return _MSD_BASE + urllib.parse.quote(path, safe="/")


# specialty key -> (Arabic label, [ (Arabic page title, publisher, url), ... ])
CATALOG: dict[str, tuple[str, list[tuple[str, str, str]]]] = {
    "heart": (
        "القلب والشرايين",
        [
            ("التوعية بارتفاع ضغط الدم", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/ChronicDisease/Pages/Hypertension.aspx"),
            ("أمراض القلب والأوعية والشرايين", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/ChronicDisease/Pages/CardiovascularDiseases.aspx"),
            ("أمراض القلب والأوعية الدموية", WHO,
             "https://www.who.int/ar/news-room/fact-sheets/detail/cardiovascular-diseases-(cvds)"),
            ("ارتفاع ضغط الدم", WHO,
             "https://www.who.int/ar/news-room/fact-sheets/detail/hypertension"),
            ("ارتفاع ضغط الدم: الأعراض والأسباب", MAYO,
             "https://www.mayoclinic.org/ar/diseases-conditions/high-blood-pressure/symptoms-causes/syc-20373410"),
        ],
    ),
    "diabetes_endocrine": (
        "السكري والغدد",
        [
            ("السكري", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/ChronicDisease/Pages/Diabetes.aspx"),
            ("مشاكل الغدة الدرقية", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/VariousTopics/Pages/ThyroidDiseases.aspx"),
            ("داء السكري", WHO,
             "https://www.who.int/ar/news-room/fact-sheets/detail/diabetes"),
            ("السكري من النوع الثاني: الأعراض والأسباب", MAYO,
             "https://www.mayoclinic.org/ar/diseases-conditions/type-2-diabetes/symptoms-causes/syc-20351193"),
        ],
    ),
    "internal": (
        "الباطنة والأعراض العامة",
        [
            ("الأعراض: دليل الأعراض العامة", MSD, _msd("symptoms")),
            ("الفحص الطبي الشامل والأدلة الصحية", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/HealthyLifestyle/Pages/GuidanceDocuments.aspx"),
        ],
    ),
    "gastro": (
        "الجهاز الهضمي",
        [
            ("التوعية بالارتجاع المريئي", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/VariousTopics/Pages/GERD.aspx"),
            ("التوعية بالتهاب القولون التقرحي", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/VariousTopics/Pages/UlcerativeColitis.aspx"),
            ("مرض الإسهال", WHO,
             "https://www.who.int/ar/news-room/fact-sheets/detail/diarrhoeal-disease"),
            ("الاضطرابات الهضمية", MSD, _msd("الاضطرابات-الهضميَّة")),
        ],
    ),
    "kidney_urinary": (
        "الكلى والمسالك البولية",
        [
            ("أمراض الكلى المزمنة", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/ChronicDisease/Pages/CKD.aspx"),
            ("التوعية بالتهاب المسالك البولية", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/VariousTopics/Pages/UrinaryTractInfection.aspx"),
            ("اضطرابات الكلى", MSD, _msd("اضطرابات-الكلى")),
            ("اضطرابات السبيل البولي", MSD, _msd("اضطرابات-السبيل-البولي")),
        ],
    ),
    "respiratory": (
        "الصدر والتنفس",
        [
            ("التوعية بالربو", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/ChronicDisease/Pages/Asthma.aspx"),
            ("الربو", WHO,
             "https://www.who.int/ar/news-room/fact-sheets/detail/asthma"),
            ("مرض الانسداد الرئوي المزمن", WHO,
             "https://www.who.int/ar/news-room/fact-sheets/detail/chronic-obstructive-pulmonary-disease-(copd)"),
            ("الربو: الأعراض والأسباب", MAYO,
             "https://www.mayoclinic.org/ar/diseases-conditions/asthma/symptoms-causes/syc-20369653"),
        ],
    ),
    "neuro": (
        "الأعصاب",
        [
            ("التوعية بالسكتة الدماغية", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/ChronicDisease/Pages/Stroke.aspx"),
            ("التصلب اللويحي", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/VariousTopics/Pages/MultipleSclerosis.aspx"),
            ("اضطرابات الدماغ والحبل الشوكي والأعصاب", MSD,
             _msd("اضطرابات-الدماغ-والحبل-الشوكي-والأعصاب")),
        ],
    ),
    "msk": (
        "العظام والمفاصل",
        [
            ("التهاب المفاصل الروماتيدي", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/VariousTopics/Pages/RheumatiodArthritis.aspx"),
            ("التوعية بالنقرس", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/VariousTopics/Pages/GoutDisease.aspx"),
            ("اضطرابات العظام والمفاصل والعضلات", MSD,
             _msd("اضطراباتُ-العظام-والمَفاصِل-والعضلات")),
        ],
    ),
    "derma": (
        "الجلدية",
        [
            ("التوعية بالصدفية", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/VariousTopics/Pages/Psoriasis.aspx"),
            ("التوعية بالبهاق", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/VariousTopics/Pages/Vitiligo.aspx"),
            ("الاضطرابات الجلدية", MSD, _msd("الاضطرابات-الجلديَّة")),
        ],
    ),
    "eyes": (
        "العيون",
        [
            ("أمراض العيون", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/VariousTopics/Pages/EyesDiseases.aspx"),
            ("التوعية بالماء الأزرق (الجلوكوما)", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/VariousTopics/Pages/Glaucoma.aspx"),
            ("التوعية بالماء الأبيض (الكاتاراكت)", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/VariousTopics/Pages/Cataract.aspx"),
            ("العمى وضعف البصر", WHO,
             "https://www.who.int/ar/news-room/fact-sheets/detail/blindness-and-visual-impairment"),
            ("اضطرابات العين", MSD, _msd("اضطرابات-العين")),
        ],
    ),
    "ent": (
        "الأنف والأذن والحنجرة",
        [
            ("الصمم وفقدان السمع", WHO,
             "https://www.who.int/ar/news-room/fact-sheets/detail/deafness-and-hearing-loss"),
            ("اضطرابات الأذن والأنف والحنجرة", MSD, _msd("اضطرابات-الأذن-والأنف-والحنجرة")),
        ],
    ),
    "dental": (
        "الأسنان",
        [
            ("صحة الفم", WHO,
             "https://www.who.int/ar/news-room/fact-sheets/detail/oral-health"),
            ("تسوس الأسنان", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/OralHealth/Pages/DentalCaries.aspx"),
            ("اضطرابات الفم والأسنان", MSD, _msd("اضطرابات-الفم-والأسنان")),
        ],
    ),
    "womens": (
        "النساء والتوليد",
        [
            ("صحة المرأة خلال الحمل", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/WomensHealth/Pages/DuringPregnancy.aspx"),
            ("التوعية بمتلازمة تكيس المبايض", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/WomensHealth/Pages/PCOS.aspx"),
            ("وفيات الأمهات", WHO,
             "https://www.who.int/ar/news-room/fact-sheets/detail/maternal-mortality"),
            ("صحة المرأة", MSD, _msd("قضايا-صحَّة-المرأة")),
        ],
    ),
    "children": (
        "الأطفال",
        [
            ("نمو الطفل", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/ChildsHealth/Pages/ChildGrowth.aspx"),
            ("التطعيمات", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/ChildsHealth/Pages/Vaccination.aspx"),
            ("تغذية الطفل", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/ChildsHealth/Pages/ChildNutrition.aspx"),
            ("تحسين فرص بقاء الأطفال على قيد الحياة وعافيتهم", WHO,
             "https://www.who.int/ar/news-room/fact-sheets/detail/children-reducing-mortality"),
            ("صحة الأطفال", MSD, _msd("قضايا-صحَّة-الأطفال")),
        ],
    ),
    "mental": (
        "الصحة النفسية",
        [
            ("الصحة النفسية", WHO,
             "https://www.who.int/ar/news-room/fact-sheets/detail/mental-health-strengthening-our-response"),
            ("الاكتئاب: الأعراض والأسباب", MAYO,
             "https://www.mayoclinic.org/ar/diseases-conditions/depression/symptoms-causes/syc-20356007"),
            ("الصحة النفسية", MSD, _msd("اضطرابات-الصحَّة-النفسيَّة")),
        ],
    ),
    "oncology": (
        "الأورام",
        [
            ("السرطان", WHO,
             "https://www.who.int/ar/news-room/fact-sheets/detail/cancer"),
            ("التوعية بالسرطان", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/ChronicDisease/Pages/Cancer.aspx"),
            ("التوعية بسرطان الثدي", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/ChronicDisease/Pages/BreastCancer.aspx"),
            ("السرطان", MSD, _msd("السَّرطان")),
        ],
    ),
    "allergy_immunity": (
        "الحساسية والمناعة",
        [
            ("حساسية الفول السوداني", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/HealthyLifestyle/Pages/PeanutsAllergy.aspx"),
            ("اضطرابات الحساسية والجهاز المناعي", MSD, _msd("الاضطرابات-المناعيَّة")),
        ],
    ),
    "nutrition": (
        "التغذية",
        [
            ("النظم الغذائية الصحية", WHO,
             "https://www.who.int/ar/news-room/fact-sheets/detail/healthy-diet"),
            ("السمنة وزيادة الوزن", WHO,
             "https://www.who.int/ar/news-room/fact-sheets/detail/obesity-and-overweight"),
            ("التوعية بالغذاء الصحي", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/HealthyLifestyle/Pages/HealthyEatingHabits.aspx"),
            ("التغذية", MSD, _msd("اضطرابات-التغذية")),
        ],
    ),
    "emergency": (
        "الطوارئ والإسعافات الأولية",
        [
            ("الإسعافات الأولية للحروق", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/FirstAid/Pages/Burns.aspx"),
            ("الإختناق (الغصة)", MOH_SA,
             "https://www.moh.gov.sa/awarenessplateform/FirstAid/Pages/Choking.aspx"),
            ("الطوارئ والإسعافات الأولية", MSD, "https://www.msdmanuals.com/ar/home/first-aid"),
            ("الإصابات والتسمم", MSD, _msd("الإصابات-والتَّسمُّم")),
        ],
    ),
    "medication": (
        "الأدوية",
        [
            ("الأدوية: الاستخدام والآثار الجانبية والتحذيرات", MSD, _msd("الأدوية")),
            ("حالات السحب والاستدعاء للأدوية", "الهيئة العامة للغذاء والدواء (السعودية)",
             "https://www.sfda.gov.sa/ar/drugs_circulars_withdrawal"),
        ],
    ),
}


# Keyword hints used to pick the specialty of a question. Arabic and English,
# deliberately specific: a generic word such as "ألم" must not decide the topic.
KEYWORDS: dict[str, tuple[str, ...]] = {
    "heart": ("قلب", "القلب", "شرايين", "صمام", "خفقان", "ضغط الدم", "الضغط", "كوليسترول", "تصلب الشرايين",
              "ذبحة", "قلبي", "heart", "cardiac", "hypertension", "blood pressure", "cholesterol", "palpitation",
              "arrhythmia", "angina", "coronary", "artery"),
    "diabetes_endocrine": ("سكري", "السكري", "سكر الدم", "الأنسولين", "انسولين", "غدة درقية", "الغدة الدرقية",
                           "هرمونات", "الغدة", "diabetes", "insulin", "thyroid", "hormone", "endocrine",
                           "hba1c", "blood sugar"),
    "gastro": ("معدة", "المعدة", "قولون", "القولون", "هضم", "الجهاز الهضمي", "ارتجاع", "حرقان", "إسهال", "اسهال",
               "إمساك", "امساك", "غازات", "انتفاخ", "كبد", "مرارة", "بواسير", "قرحة", "قولون عصبي",
               "stomach", "gastric", "colon", "ibs", "reflux", "gerd", "diarrhea", "diarrhoea", "constipation",
               "indigestion", "liver", "gallbladder", "hemorrhoid", "ulcer", "bloating"),
    "kidney_urinary": ("كلى", "الكلى", "كلية", "الكليتين", "مسالك", "بول", "تبول", "حرقان البول", "حصوة", "حصى",
                       "بروتين في البول", "غسيل كلوي", "kidney", "renal", "urinary", "urine", "bladder", "uti",
                       "kidney stone", "dialysis", "proteinuria"),
    "respiratory": ("تنفس", "التنفس", "كحة", "سعال", "ربو", "صدر", "الصدر", "بلغم", "نهجان", "نهجان", "شعبي",
                    "رئة", "الرئة", "shortness of breath", "breath", "cough", "asthma", "wheeze", "copd",
                    "bronchitis", "pneumonia", "lung", "phlegm"),
    "neuro": ("صداع", "الصداع", "شقيقة", "نصفي", "دوخة", "دوخه", "دوار", "تنميل", "تشنج", "صرع", "نسيان",
              "أعصاب", "اعصاب", "جلطة دماغية", "سكتة دماغية", "رقبة", "عصب", "رعشة", "headache", "migraine",
              "dizziness", "vertigo", "numbness", "tingling", "seizure", "epilepsy", "nerve", "neuropathy",
              "stroke", "memory loss"),
    "msk": ("ظهر", "الظهر", "ضهر", "ضهري", "أسفل الظهر", "فقرات", "الفقرات", "غضروف", "خشونة", "مفصل", "مفاصل",
            "ركبة", "الركبة", "كتف", "رقبة", "عضلات", "شد عضلي", "نقرس", "روماتيزم", "هشاشة", "كعب", "كعب القدم",
            "back pain", "lower back", "spine", "disc", "herniated", "joint", "knee", "shoulder", "arthritis",
            "gout", "muscle", "osteoporosis", "heel", "plantar"),
    "derma": ("جلد", "الجلد", "حكة", "حكه", "طفح", "بقع", "صدفية", "بهاق", "حب الشباب", "حبوب", "إكزيما", "اكزيما",
              "قشرة", "تساقط الشعر", "فطريات", "skin", "rash", "itch", "acne", "eczema", "psoriasis", "vitiligo",
              "dermatitis", "hair loss", "fungal"),
    "eyes": ("عين", "العين", "عيني", "عيون", "نظر", "البصر", "رؤية", "الرؤية", "زغللة", "دموع", "احمرار العين",
             "قرنية", "شبكية", "جلوكوما", "ماء أزرق", "eye", "eyes", "vision", "blurry", "cornea", "retina",
             "glaucoma", "cataract", "conjunctivitis"),
    "ent": ("أذن", "الأذن", "سمع", "السمع", "طنين", "أنف", "الأنف", "زور", "الزور", "حلق", "الحلق", "لوز",
            "جيوب", "الجيوب", "حنجرة", "شخير", "ear", "hearing", "tinnitus", "nose", "sinus", "throat",
            "tonsil", "sore throat", "snoring", "larynx"),
    "dental": ("سن", "الأسنان", "ضرس", "لثة", "اللثة", "تسوس", "حشو", "خلع", "تقويم", "رائحة الفم",
               "tooth", "teeth", "dental", "gum", "cavity", "molar", "braces", "bad breath"),
    "womens": ("حمل", "الحمل", "حامل", "دورة", "الدورة", "طمث", "حيض", "رحم", "الرحم", "مبيض", "تكيس المبايض",
               "إفرازات", "ولادة", "رضاعة", "سن اليأس", "pregnancy", "pregnant", "period", "menstrual",
               "uterus", "ovary", "pcos", "vaginal", "breastfeeding", "menopause", "contraception"),
    "children": ("طفل", "الطفل", "أطفال", "اطفال", "رضيع", "بيبي", "حديث الولادة", "تطعيم", "تسنين", "حرارة الطفل",
                 "child", "children", "baby", "infant", "newborn", "toddler", "vaccination", "teething"),
    "mental": ("نفسي", "نفسية", "اكتئاب", "قلق", "توتر", "وسواس", "خوف", "ذعر", "ضغط نفسي", "انتحار", "أرق",
               "insomnia", "depression", "anxiety", "panic", "ocd", "stress", "mental", "psychological",
               "suicidal", "mood"),
    "oncology": ("سرطان", "السرطان", "ورم", "أورام", "اورام", "كيماوي", "علاج كيميائي", "إشعاعي", "خزعة",
                 "cancer", "tumor", "tumour", "chemo", "chemotherapy", "radiation", "biopsy", "oncology",
                 "malignant", "leukemia"),
    "allergy_immunity": ("حساسية", "الحساسية", "أرتيكاريا", "ارتكاريا", "مناعة", "المناعة", "تحسس", "أدوية حساسية",
                         "allergy", "allergic", "hives", "urticaria", "immunity", "immune", "autoimmune",
                         "anaphylaxis", "intolerance"),
    "nutrition": ("تغذية", "التغذية", "وزن", "الوزن", "سمنة", "نحافة", "دايت", "رجيم", "فيتامين", "حديد", "كالسيوم",
                  "بروتين", "أكل", "طعام", "nutrition", "diet", "weight", "obesity", "vitamin", "iron",
                  "calcium", "protein", "food", "bmi", "supplement"),
    "emergency": ("إسعاف", "اسعاف", "إسعافات", "حروق", "حرق", "اختناق", "غصة", "غرق", "تسمم", "كسر", "جرح",
                  "نزيف", "first aid", "burn", "choking", "drowning", "poisoning", "fracture", "wound",
                  "bleeding", "emergency"),
    "medication": ("دواء", "الدواء", "أدوية", "ادوية", "جرعة", "الجرعة", "حبوب منع", "مضاد حيوي", "مسكن",
                   "آثار جانبية", "اثار جانبية", "تفاعل دوائي", "medicine", "medication", "drug", "dose",
                   "dosage", "side effect", "antibiotic", "painkiller", "prescription", "interaction"),
}


# Condition-level deep links for the complaints people ask about most often.
# (keywords, Arabic page title, publisher, url) - checked on the same date.
CONDITIONS: list[tuple[tuple[str, ...], str, str, str]] = [
    (("صداع نصفي", "الصداع النصفي", "الشقيقة", "شقيقه", "migraine"),
     "صداع نصفي: الأعراض والأسباب", MAYO,
     "https://www.mayoclinic.org/ar/diseases-conditions/migraine-headache/symptoms-causes/syc-20360201"),
    (("الم في الظهر", "ألم في الظهر", "وجع في الظهر", "اسفل الظهر", "أسفل الظهر", "ضهر", "ضهري",
      "back pain", "lower back"),
     "ألم في الظهر: الأعراض والأسباب", MAYO,
     "https://www.mayoclinic.org/ar/diseases-conditions/back-pain/symptoms-causes/syc-20369906"),
    (("زكام", "برد", "رشح", "نزلة برد", "نزله برد", "common cold"),
     "نزلات البرد: الأعراض والأسباب", MAYO,
     "https://www.mayoclinic.org/ar/diseases-conditions/common-cold/symptoms-causes/syc-20351605"),
    (("انفلونزا", "إنفلونزا", "الانفلونزا", "flu", "influenza"),
     "التوعية بالإنفلونزا", MOH_SA,
     "https://www.moh.gov.sa/awarenessplateform/VariousTopics/Pages/Influenza.aspx"),
    (("التهاب الحلق", "الزور", "الزور", "الحلق", "sore throat"),
     "التهاب الحلق: الأعراض والأسباب", MAYO,
     "https://www.mayoclinic.org/ar/diseases-conditions/sore-throat/symptoms-causes/syc-20351635"),
    (("الجيوب", "جيوب انفيه", "جيوب أنفية", "sinus"),
     "التهاب الجيوب الأنفية الحاد: الأعراض والأسباب", MAYO,
     "https://www.mayoclinic.org/ar/diseases-conditions/acute-sinusitis/symptoms-causes/syc-20351671"),
    (("انيميا", "أنيميا", "فقر الدم", "فقر دم", "anemia", "anaemia"),
     "الأنيميا (فقر الدم): الأعراض والأسباب", MAYO,
     "https://www.mayoclinic.org/ar/diseases-conditions/anemia/symptoms-causes/syc-20351360"),
    (("التهاب المسالك", "حرقان البول", "حرقان في البول", "عدوى الجهاز البولي", "uti", "urinary tract infection"),
     "عدوى الجهاز البولي: الأعراض والأسباب", MAYO,
     "https://www.mayoclinic.org/ar/diseases-conditions/urinary-tract-infection/symptoms-causes/syc-20353447"),
    (("ارتجاع", "حرقان في المعده", "حرقان المعده", "gerd", "reflux"),
     "داء الارتجاع المعدي المريئي: الأعراض والأسباب", MAYO,
     "https://www.mayoclinic.org/ar/diseases-conditions/gerd/symptoms-causes/syc-20361940"),
    (("قولون عصبي", "القولون المتهيج", "متلازمه القولون", "ibs"),
     "متلازمة القولون المتهيج: الأعراض والأسباب", MAYO,
     "https://www.mayoclinic.org/ar/diseases-conditions/irritable-bowel-syndrome/symptoms-causes/syc-20360016"),
    (("حصوه", "حصوة", "حصى", "kidney stone"),
     "حصوات في الكلى: الأعراض والأسباب", MAYO,
     "https://www.mayoclinic.org/ar/diseases-conditions/kidney-stones/symptoms-causes/syc-20355755"),
    (("حب الشباب", "حبوب في الوجه", "acne"),
     "حب الشباب (البثور): الأعراض والأسباب", MAYO,
     "https://www.mayoclinic.org/ar/diseases-conditions/acne/symptoms-causes/syc-20368047"),
    (("قلق", "نوبات هلع", "هلع", "anxiety", "panic"),
     "اضطرابات القلق: الأعراض والأسباب", MAYO,
     "https://www.mayoclinic.org/ar/diseases-conditions/anxiety/symptoms-causes/syc-20350961"),
    (("اكتئاب", "اكتئابي", "depression"),
     "التوعية بالاكتئاب", MOH_SA,
     "https://www.moh.gov.sa/awarenessplateform/VariousTopics/Pages/Depression.aspx"),
    (("كوليسترول", "الكوليسترول", "cholesterol"),
     "ارتفاع نسبة الكوليسترول: الأعراض والأسباب", MAYO,
     "https://www.mayoclinic.org/ar/diseases-conditions/high-blood-cholesterol/symptoms-causes/syc-20350800"),
    (("خشونه", "خشونة", "الفصال العظمي", "osteoarthritis"),
     "الفصال العظمي: الأعراض والأسباب", MAYO,
     "https://www.mayoclinic.org/ar/diseases-conditions/osteoarthritis/symptoms-causes/syc-20351925"),
    (("اكزيما", "إكزيما", "التهاب الجلد التاتبي", "eczema"),
     "التهاب الجلد التأتبي (الإكزيما): الأعراض والأسباب", MAYO,
     "https://www.mayoclinic.org/ar/diseases-conditions/atopic-dermatitis-eczema/symptoms-causes/syc-20353273"),
    (("هشاشه", "هشاشة", "osteoporosis"),
     "التوعية بمرض هشاشة العظام", MOH_SA,
     "https://www.moh.gov.sa/awarenessplateform/VariousTopics/Pages/Osteoporosis.aspx"),
]


_WORD_SPLIT = re.compile(r"[^\w\u0600-\u06FF]+")


_ARABIC_LETTER = re.compile(r"[\u0600-\u06FF]")


def matches_word(needle: str, haystack: str) -> bool:
    """True when `needle` occurs in `haystack` as a word of its own.

    Latin words match anywhere inside the haystack, so "symptom" still finds
    "symptoms". Arabic words must be a whole token, with the prefixes ال / و /
    ب / ل / بال / لل allowed: matching Arabic anywhere made "سكري" (diabetes)
    match inside "سكريبت" (script), which turned a request for code into a
    medical question about diabetes.
    """
    if not needle or not haystack:
        return False
    if " " in needle:
        return needle in haystack
    if not _ARABIC_LETTER.search(needle):
        if len(needle) >= 4:
            return needle in haystack
        tokens = _WORD_SPLIT.split(haystack)
        variants = {needle, "ال" + needle, "و" + needle, "وال" + needle, "ب" + needle, "ل" + needle}
        return any(token in variants for token in tokens)
    tokens = _WORD_SPLIT.split(haystack)
    variants = {
        needle,
        "ال" + needle,
        "و" + needle,
        "وال" + needle,
        "ب" + needle,
        "ل" + needle,
        "بال" + needle,
        "لل" + needle,
    }
    return any(token in variants for token in tokens)


def _normalize(text: str) -> str:
    """Lowercase and strip Arabic diacritics so keyword matching is stable."""
    if not text:
        return ""
    lowered = text.lower()
    lowered = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", lowered)
    lowered = re.sub(r"[إأآ]", "ا", lowered)
    lowered = lowered.replace("ى", "ي").replace("ة", "ه")
    return lowered


def detect_specialties(text: str, max_specialties: int = 2) -> list[str]:
    """Return the specialty keys that best match a question, best first."""
    haystack = _normalize(text)
    if not haystack:
        return []

    scores: dict[str, int] = {}
    for key, words in KEYWORDS.items():
        score = 0
        for word in words:
            needle = _normalize(word)
            if not needle:
                continue
            if matches_word(needle, haystack):
                # Longer, more specific phrases outrank short generic words.
                score += 2 if len(needle) >= 5 else 1
        if score:
            scores[key] = score

    if not scores:
        return []
    ordered = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    top = ordered[0][1]
    # Only keep a second specialty when it is close to the best match.
    picked = [key for key, score in ordered[:max_specialties] if score * 2 >= top]
    return picked


_TITLE_STOPWORDS = {
    "التوعية", "أمراض", "الطبي", "الطبية", "دليل", "بالعربية", "منظمة", "العالمية",
    "الاعراض", "الأعراض", "الاسباب", "الأسباب", "والاسباب", "والأعراض", "و", "في", "من", "على",
}


def _title_tokens(text: str) -> list[str]:
    """Distinctive words of a page title, for matching it to the topic."""
    normalized = _normalize(text)
    tokens = [token for token in _WORD_SPLIT.split(normalized) if len(token) >= 3]
    return [token for token in tokens if token not in _TITLE_STOPWORDS]


def _strip_al(text: str) -> str:
    return re.sub(r"(?:^|(?<=\s))ال", "", text)


def catalog_sources(text: str, max_items: int = 3, retrieved_at: str | None = None) -> list[dict[str, str]]:
    """Pick verified Arabic deep links for the topic of `text`.

    Returns dicts shaped for the API's SourceItem model (title, publisher, url,
    retrieved_at) so the UI renders them as clickable official references.
    """
    specialties = detect_specialties(text)
    timestamp = retrieved_at or datetime.now(timezone.utc).isoformat()
    sources: list[dict[str, str]] = []
    seen: set[str] = set()

    # Condition-specific pages first: they are the closest match to the topic.
    haystack = _normalize(text)
    haystack_no_al = _strip_al(haystack)
    for words, title, publisher, url in CONDITIONS:
        if url in seen:
            continue
        if any(
            matches_word(_normalize(word), haystack)
            or matches_word(_strip_al(_normalize(word)), haystack_no_al)
            for word in words
        ):
            seen.add(url)
            sources.append({
                "title": title,
                "publisher": publisher,
                "url": url,
                "retrieved_at": timestamp,
            })
            if len(sources) >= max_items:
                return sources

    if not specialties:
        return sources

    # Rank every candidate page by how many of its own title words appear in the
    # topic. Taking each specialty's list in catalog order put stroke and MS
    # pages in front of the hypertension page for a blood-pressure question.
    ranked: list[tuple[int, int, int, str, str, str]] = []
    for specialty_rank, key in enumerate(specialties):
        label, links = CATALOG[key]
        for position, (title, publisher, url) in enumerate(links):
            if url in seen:
                continue
            score = sum(
                1 for token in _title_tokens(title)
                if token in haystack or _strip_al(token) in haystack_no_al
            )
            ranked.append((-score, specialty_rank, position, title, f"{publisher} · {label}", url))

    ranked.sort()
    relevant = [row for row in ranked if row[0] < 0]
    if sources or relevant:
        # Already found on-topic pages: never pad with unrelated conditions in the same specialty.
        ranked = relevant
    for _score, _specialty_rank, _position, title, publisher, url in ranked:
        if url in seen:
            continue
        seen.add(url)
        sources.append({
            "title": title,
            "publisher": publisher,
            "url": url,
            "retrieved_at": timestamp,
        })
        if len(sources) >= max_items:
            return sources
    return sources


def all_catalog_urls() -> list[str]:
    """Every URL in the catalog, for the verification script and tests."""
    urls: list[str] = []
    for _label, links in CATALOG.values():
        for _title, _publisher, url in links:
            urls.append(url)
    for _words, _title, _publisher, url in CONDITIONS:
        urls.append(url)
    return urls


def specialty_summary() -> Iterable[tuple[str, str, int]]:
    """(key, Arabic label, number of verified links) for reporting."""
    for key, (label, links) in CATALOG.items():
        yield key, label, len(links)
