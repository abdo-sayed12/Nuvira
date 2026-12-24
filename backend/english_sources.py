"""Curated catalog of official English-language health sources with deep links.

Counterpart to arabic_sources.py, so an English answer cites English pages the
same way an Arabic answer cites Arabic ones.

Every URL below was fetched on 2026-12-23: HTTP 200, the page itself is the topic
page (never a homepage, never a search result), and the title is recorded next to
it. WHO, MedlinePlus and NHS were checked with an HTTP client; Mayo Clinic blocks
non-browser clients, so its pages were opened in a real browser and the page
title confirmed.
"""

from __future__ import annotations

from datetime import datetime, timezone

from backend.arabic_sources import detect_specialties, matches_word, _normalize, _title_tokens

VERIFIED_ON = "2026-12-23"

WHO = "World Health Organization (WHO)"
MEDLINE = "MedlinePlus (U.S. National Library of Medicine)"
NHS = "NHS (UK)"
MAYO = "Mayo Clinic"

# specialty key -> (label, [(title, publisher, url), ...])
CATALOG: dict[str, tuple[str, list[tuple[str, str, str]]]] = {
    "heart": (
        "Heart and circulation",
        [
            ("High blood pressure", WHO,
             "https://www.who.int/news-room/fact-sheets/detail/hypertension"),
            ("Cardiovascular diseases", WHO,
             "https://www.who.int/news-room/fact-sheets/detail/cardiovascular-diseases-(cvds)"),
            ("High Blood Pressure", MEDLINE,
             "https://medlineplus.gov/highbloodpressure.html"),
            ("High blood pressure (hypertension)", NHS,
             "https://www.nhs.uk/conditions/high-blood-pressure-hypertension/"),
            ("High blood pressure (hypertension)", MAYO,
             "https://www.mayoclinic.org/diseases-conditions/high-blood-pressure/symptoms-causes/syc-20373410"),
        ],
    ),
    "diabetes_endocrine": (
        "Diabetes and hormones",
        [
            ("Diabetes", WHO,
             "https://www.who.int/news-room/fact-sheets/detail/diabetes"),
            ("Diabetes", MEDLINE,
             "https://medlineplus.gov/diabetes.html"),
            ("Type 2 diabetes", NHS,
             "https://www.nhs.uk/conditions/type-2-diabetes/"),
            ("Thyroid Diseases", MEDLINE,
             "https://medlineplus.gov/thyroiddiseases.html"),
            ("Type 2 diabetes", MAYO,
             "https://www.mayoclinic.org/diseases-conditions/type-2-diabetes/symptoms-causes/syc-20351193"),
        ],
    ),
    "respiratory": (
        "Chest and breathing",
        [
            ("Asthma", WHO,
             "https://www.who.int/news-room/fact-sheets/detail/asthma"),
            ("Asthma", MEDLINE,
             "https://medlineplus.gov/asthma.html"),
            ("Asthma", NHS,
             "https://www.nhs.uk/conditions/asthma/"),
            ("Chronic obstructive pulmonary disease", WHO,
             "https://www.who.int/news-room/fact-sheets/detail/chronic-obstructive-pulmonary-disease-(copd)"),
            ("Chronic obstructive pulmonary disease", NHS,
             "https://www.nhs.uk/conditions/chronic-obstructive-pulmonary-disease-copd/"),
            ("Asthma", MAYO,
             "https://www.mayoclinic.org/diseases-conditions/asthma/symptoms-causes/syc-20369653"),
        ],
    ),
    "gastro": (
        "Digestive system",
        [
            ("Diarrhoeal disease", WHO,
             "https://www.who.int/news-room/fact-sheets/detail/diarrhoeal-disease"),
            ("GERD", MEDLINE,
             "https://medlineplus.gov/gerd.html"),
            ("Heartburn and acid reflux", NHS,
             "https://www.nhs.uk/conditions/heartburn-and-acid-reflux/"),
            ("Irritable Bowel Syndrome", MEDLINE,
             "https://medlineplus.gov/irritablebowelsyndrome.html"),
            ("Gastroesophageal reflux disease (GERD)", MAYO,
             "https://www.mayoclinic.org/diseases-conditions/gerd/symptoms-causes/syc-20361940"),
        ],
    ),
    "kidney_urinary": (
        "Kidneys and urinary tract",
        [
            ("Urinary Tract Infections", MEDLINE,
             "https://medlineplus.gov/urinarytractinfections.html"),
            ("Urinary tract infections", NHS,
             "https://www.nhs.uk/conditions/urinary-tract-infections-utis/"),
            ("Kidney Stones", MEDLINE,
             "https://medlineplus.gov/kidneystones.html"),
            ("Urinary tract infection (UTI)", MAYO,
             "https://www.mayoclinic.org/diseases-conditions/urinary-tract-infection/symptoms-causes/syc-20353447"),
        ],
    ),
    "neuro": (
        "Nerves and brain",
        [
            ("Migraine", MEDLINE,
             "https://medlineplus.gov/migraine.html"),
            ("Migraine", NHS,
             "https://www.nhs.uk/conditions/migraine/"),
            ("Stroke", MEDLINE,
             "https://medlineplus.gov/stroke.html"),
            ("Stroke", NHS,
             "https://www.nhs.uk/conditions/stroke/"),
            ("Migraine", MAYO,
             "https://www.mayoclinic.org/diseases-conditions/migraine-headache/symptoms-causes/syc-20360201"),
        ],
    ),
    "msk": (
        "Bones, joints and back",
        [
            ("Back Pain", MEDLINE,
             "https://medlineplus.gov/backpain.html"),
            ("Back pain", NHS,
             "https://www.nhs.uk/conditions/back-pain/"),
            ("Osteoarthritis", NHS,
             "https://www.nhs.uk/conditions/osteoarthritis/"),
            ("Osteoporosis", NHS,
             "https://www.nhs.uk/conditions/osteoporosis/"),
            ("Back pain", MAYO,
             "https://www.mayoclinic.org/diseases-conditions/back-pain/symptoms-causes/syc-20369906"),
        ],
    ),
    "derma": (
        "Skin",
        [
            ("Eczema", MEDLINE,
             "https://medlineplus.gov/eczema.html"),
            ("Atopic eczema", NHS,
             "https://www.nhs.uk/conditions/atopic-eczema/"),
            ("Acne", NHS,
             "https://www.nhs.uk/conditions/acne/"),
            ("Atopic dermatitis (eczema)", MAYO,
             "https://www.mayoclinic.org/diseases-conditions/atopic-dermatitis-eczema/symptoms-causes/syc-20353273"),
        ],
    ),
    "eyes": (
        "Eyes and vision",
        [
            ("World report on vision", WHO,
             "https://www.who.int/publications/i/item/9789241516570"),
            ("Eye Care", MEDLINE,
             "https://medlineplus.gov/eyecare.html"),
        ],
    ),
    "ent": (
        "Ear, nose and throat",
        [
            ("Sore Throat", MEDLINE,
             "https://medlineplus.gov/sorethroat.html"),
            ("Sore throat", NHS,
             "https://www.nhs.uk/conditions/sore-throat/"),
            ("Sore throat", MAYO,
             "https://www.mayoclinic.org/diseases-conditions/sore-throat/symptoms-causes/syc-20351635"),
        ],
    ),
    "dental": (
        "Teeth and mouth",
        [
            ("Oral health", WHO,
             "https://www.who.int/news-room/fact-sheets/detail/oral-health"),
            ("Tooth decay", NHS,
             "https://www.nhs.uk/conditions/tooth-decay/"),
        ],
    ),
    "mental": (
        "Mental health",
        [
            ("Depression", WHO,
             "https://www.who.int/news-room/fact-sheets/detail/depression"),
            ("Generalised anxiety disorder", NHS,
             "https://www.nhs.uk/conditions/generalised-anxiety-disorder/"),
            ("Depression (major depressive disorder)", MAYO,
             "https://www.mayoclinic.org/diseases-conditions/depression/symptoms-causes/syc-20356007"),
        ],
    ),
    "oncology": (
        "Cancer",
        [
            ("Cancer", WHO,
             "https://www.who.int/news-room/fact-sheets/detail/cancer"),
            ("Cancer", MEDLINE,
             "https://medlineplus.gov/cancer.html"),
        ],
    ),
    "nutrition": (
        "Nutrition and weight",
        [
            ("Healthy diet", WHO,
             "https://www.who.int/news-room/fact-sheets/detail/healthy-diet"),
            ("Obesity and overweight", WHO,
             "https://www.who.int/news-room/fact-sheets/detail/obesity-and-overweight"),
            ("Nutrition", MEDLINE,
             "https://medlineplus.gov/nutrition.html"),
        ],
    ),
    "allergy_immunity": (
        "Allergy and immunity",
        [
            ("Allergy", MEDLINE,
             "https://medlineplus.gov/allergy.html"),
            ("Allergies", NHS,
             "https://www.nhs.uk/conditions/allergies/"),
        ],
    ),
    "children": (
        "Child health",
        [
            ("Children: improving survival and well-being", WHO,
             "https://www.who.int/news-room/fact-sheets/detail/children-reducing-mortality"),
        ],
    ),
    "womens": (
        "Pregnancy and women's health",
        [
            ("Pregnancy", MEDLINE,
             "https://medlineplus.gov/pregnancy.html"),
            ("Pregnancy", NHS,
             "https://www.nhs.uk/pregnancy/"),
        ],
    ),
    "emergency": (
        "Emergency care",
        [
            ("Emergency Medical Services", MEDLINE,
             "https://medlineplus.gov/emergencymedicalservices.html"),
        ],
    ),
    "medication": (
        "Medicines",
        [
            ("Drugs and Supplements", MEDLINE,
             "https://medlineplus.gov/druginformation.html"),
        ],
    ),
}

# Topic-level deep links for the complaints people ask about most often.
CONDITIONS: list[tuple[tuple[str, ...], str, str, str]] = [
    (("migraine", "migraine headache"),
     "Migraine: symptoms and causes", "Mayo Clinic",
     "https://www.mayoclinic.org/diseases-conditions/migraine-headache/symptoms-causes/syc-20360201"),
    (("back pain", "lower back", "backache"),
     "Back pain: symptoms and causes", "Mayo Clinic",
     "https://www.mayoclinic.org/diseases-conditions/back-pain/symptoms-causes/syc-20369906"),
    (("sore throat", "throat pain"),
     "Sore throat: symptoms and causes", "Mayo Clinic",
     "https://www.mayoclinic.org/diseases-conditions/sore-throat/symptoms-causes/syc-20351635"),
    (("gerd", "reflux", "heartburn", "acid reflux"),
     "Gastroesophageal reflux disease (GERD)", "Mayo Clinic",
     "https://www.mayoclinic.org/diseases-conditions/gerd/symptoms-causes/syc-20361940"),
    (("urinary tract infection", "uti", "burning urine"),
     "Urinary tract infection (UTI)", "Mayo Clinic",
     "https://www.mayoclinic.org/diseases-conditions/urinary-tract-infection/symptoms-causes/syc-20353447"),
    (("eczema", "atopic dermatitis"),
     "Atopic dermatitis (eczema)", "Mayo Clinic",
     "https://www.mayoclinic.org/diseases-conditions/atopic-dermatitis-eczema/symptoms-causes/syc-20353273"),
    (("depression", "depressed"),
     "Depression (major depressive disorder)", "Mayo Clinic",
     "https://www.mayoclinic.org/diseases-conditions/depression/symptoms-causes/syc-20356007"),
    (("anxiety", "panic"),
     "Anxiety disorders", "MedlinePlus (U.S. National Library of Medicine)",
     "https://medlineplus.gov/anxiety.html"),
    (("irritable bowel", "ibs"),
     "Irritable bowel syndrome", "NHS (UK)",
     "https://www.nhs.uk/conditions/irritable-bowel-syndrome-ibs/"),
    (("kidney stone", "renal colic"),
     "Kidney stones", "MedlinePlus (U.S. National Library of Medicine)",
     "https://medlineplus.gov/kidneystones.html"),
    (("anaemia", "anemia", "low iron"),
     "Anemia", "MedlinePlus (U.S. National Library of Medicine)",
     "https://medlineplus.gov/anemia.html"),
    (("high blood pressure", "hypertension"),
     "High blood pressure (hypertension)", "Mayo Clinic",
     "https://www.mayoclinic.org/diseases-conditions/high-blood-pressure/symptoms-causes/syc-20373410"),
    (("type 2 diabetes", "diabetes"),
     "Type 2 diabetes: symptoms and causes", "Mayo Clinic",
     "https://www.mayoclinic.org/diseases-conditions/type-2-diabetes/symptoms-causes/syc-20351193"),
    (("asthma", "wheezing"),
     "Asthma", "Mayo Clinic",
     "https://www.mayoclinic.org/diseases-conditions/asthma/symptoms-causes/syc-20369653"),
    (("acne", "pimples"),
     "Acne", "NHS (UK)",
     "https://www.nhs.uk/conditions/acne/"),
    (("stroke", "face droop", "slurred speech"),
     "Stroke", "NHS (UK)",
     "https://www.nhs.uk/conditions/stroke/"),
]


def catalog_sources(text: str, max_items: int = 3, retrieved_at: str | None = None) -> list[dict[str, str]]:
    """Pick verified English deep links for the topic of `text`.

    Mirrors arabic_sources.catalog_sources: condition pages first, then the
    specialty pages ranked by how many of their title words appear in the topic.
    """
    specialties = detect_specialties(text)
    timestamp = retrieved_at or datetime.now(timezone.utc).isoformat()
    sources: list[dict[str, str]] = []
    seen: set[str] = set()

    haystack = _normalize(text)
    for words, title, publisher, url in CONDITIONS:
        if url in seen:
            continue
        if any(matches_word(_normalize(word), haystack) for word in words):
            seen.add(url)
            sources.append({"title": title, "publisher": publisher, "url": url, "retrieved_at": timestamp})
            if len(sources) >= max_items:
                return sources

    if not specialties:
        return sources

    ranked: list[tuple[int, int, int, str, str, str]] = []
    for specialty_rank, key in enumerate(specialties):
        label, links = CATALOG[key]
        for position, (title, publisher, url) in enumerate(links):
            if url in seen:
                continue
            score = sum(1 for token in _title_tokens(title) if token in haystack)
            ranked.append((-score, specialty_rank, position, title, f"{publisher} · {label}", url))

    ranked.sort()
    relevant = [row for row in ranked if row[0] < 0]
    if len(relevant) >= 3:
        ranked = relevant
    for _score, _rank, _position, title, publisher, url in ranked:
        if url in seen:
            continue
        if _score == 0 and len(sources) >= 3:
            continue
        seen.add(url)
        sources.append({"title": title, "publisher": publisher, "url": url, "retrieved_at": timestamp})
        if len(sources) >= max_items:
            return sources
    return sources


def all_catalog_urls() -> list[str]:
    """Every catalog URL, deduplicated (a page can serve more than one specialty)."""
    urls: list[str] = []
    for _label, links in CATALOG.values():
        for _title, _publisher, url in links:
            if url not in urls:
                urls.append(url)
    for _words, _title, _publisher, url in CONDITIONS:
        if url not in urls:
            urls.append(url)
    return urls
