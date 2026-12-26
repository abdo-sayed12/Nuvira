"""Clean and ingest the four commercial medical corpora into a separate FTS5 index.

Leaves data/processed/my_rag (the seven-publisher index) completely untouched.
Strips doctor names, salutations, consultation IDs, closing prayers, and noisy headers.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import unicodedata
from typing import Any

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORPORA_DIR = os.path.join(ROOT_DIR, "data", "corpora")
OUT_DIR = os.path.join(ROOT_DIR, "data", "processed", "medical_corpus")
HOLDOUT_PATH = os.path.join(ROOT_DIR, "eval", "holdout_200_shifaa.json")
DATA_SOURCES_PATH = os.path.join(ROOT_DIR, "DATA-SOURCES.md")

_SALUTATION_LINE_RE = re.compile(
    r"^\s*(?:"
    r"بسم\s+الله\s+الرحمن\s+الرحيم.*|"
    r"(?:الأخ|الأخت|الابن|الابنة|السائل|السائلة|أخي|أختي|ابني|ابنتي)\s+(?:الفاضل|الفاضلة|الكريم|الكريمة|العزيز|العزيزة).*|"
    r".{0,70}حفظ(?:ه|ها|كم|هم)\s+الله.*|"
    r"(?:و)?السلام\s+عليكم.*|"
    r"وعليكم\s+السلام.*|"
    r"تحية\s+طيبة.*|"
    r"و?بعد\s*[:،.\-]*$|"
    r"شكر[اًا]?\s+عل(?:ى|ي)\s+تواصل.*|"
    r"(?:أهل[اًا]?|مرحب[اًا]?)\s+(?:وسهل[اًا]?\s+)?بك(?:م)?(?:\s+في\s+.*)?$|"
    r"شفا(?:ك|كم|ه|ها|هم)\s+الله.*|"
    r"(?:أسأل|نسأل|نرجو\s+من)\s+الله\s+.*|"
    r"بارك(?:َ)?\s+الله\s+فيك.*|"
    r"(?:و)?جزاك(?:م)?\s+الله\s+خير.*|"
    r"(?:و)?بالله\s+التوفيق.*|"
    r"(?:و)?الله\s+(?:الموفق|الشافي|المستعان).*|"
    r"دمت(?:م)?\s+(?:في\s+)?(?:أمان|حفظ|رعاية)\s+الله.*|"
    r"مع\s+(?:تمنياتنا|خالص\s+التمنيات).*|"
    r".*(?:الشبكة\s+الإسلامية|إسلام\s+ويب|islamweb).*"
    r")\s*$",
    flags=re.IGNORECASE,
)

_INLINE_NOISE_RE = re.compile(
    r"(?:"
    r"بسم\s+الله\s+الرحمن\s+الرحيم[\s،.:-]*|"
    r"(?:الأخ|الأخت|السائل|السائلة)\s+(?:الفاضل|الفاضلة|الكريم|الكريمة)\s*(?:/\s*[^،.\n]+)?|"
    r"–?\s*حفظ(?:ه|ها|كم)\s+الله(?:\s+تعالى)?\.?\s*–?|"
    r"-\s*(?:إن\s+شاء\s+الله(?:\s+تعالى)?|يا\s+أخت\s+[^\n-]+)\s*-|"
    r"(?:و)?السلام\s+عليكم(?:\s+ورحمة\s+الله(?:\s+وبركاته)?)?[\s،.:؛\-]*(?:وبعد\s*[:،.\-]*)?|"
    r"(?:و)?رحمة\s*الله\s+وبركاته[\s،.:؛\-]*|"
    r"شفا(?:ك|كم|ه|ها)\s+الله(?:\s+وعافا(?:ك|كم|ه|ها))?[\s،.!]*|"
    r"(?:و)?بارك(?:َ)?\s+الله\s+فيك(?:م)?[\s،.!]*|"
    r"(?:و)?جزاك(?:م)?\s+الله\s+خير[اًا]?[\s،.!]*|"
    r"(?:و)?بالله\s+التوفيق(?:\s+والسداد)?[\s،.!]*|"
    r"شكر[اًا]?\s+عل(?:ى|ي)\s+تواصل(?:كم)?\s+مع\s+(?:الشبكة\s+الإسلامية|موقع\s+إسلام\s+ويب|إسلام\s+ويب)[\s،.!]*|"
    r"(?:في\s+)?(?:الشبكة\s+الإسلامية|موقع\s+إسلام\s+ويب|إسلام\s+ويب)"
    r")",
    flags=re.IGNORECASE,
)

_IDENTIFIERS_RE = re.compile(
    r"(?:"
    r"https?://\S+|www\.\S+|[\w.+-]+@[\w-]+\.[\w.-]+|"
    r"(?:استشارة|سؤال)\s*رقم\s*[:#]?\s*\d+|"
    r"(?:د\.|دكتور|الدكتور|الدكتورة)\s+[^\s،.\n]+(?:\s+[^\s،.\n]+)?"
    r")",
    flags=re.IGNORECASE,
)

_LICENSE_NOISE_RE = re.compile(
    r"\b(?:cc\s*[-_]?\s*by(?:\s*[-_]?\s*(?:sa|nc|nd))?(?:\s*\d+(?:\.\d+)?)?|creative\s+commons|all\s+rights\s+reserved)\b",
    flags=re.IGNORECASE,
)


def normalize_search_text(text: str) -> str:
    """Normalize Arabic/English text for consistent lexical FTS5 indexing & lookup."""
    s = unicodedata.normalize("NFKC", text or "").lower()
    s = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", s)
    s = re.sub(r"[أإآ]", "ا", s)
    s = s.replace("ى", "ي").replace("ة", "ه")
    s = re.sub(r"[^\w\s\u0600-\u06FF-]", " ", s)
    return " ".join(s.split())


def _strip_tashkeel(text: str) -> str:
    return re.sub(r"[\u064b-\u065f\u0670]", "", text or "")


def clean_shifaa_text(text: str, is_answer: bool = False) -> str:
    cleaned = (text or "").replace("\r\n", "\n").strip()
    cleaned = _IDENTIFIERS_RE.sub(" ", cleaned)

    kept_lines: list[str] = []
    for raw_line in cleaned.split("\n"):
        line = _strip_tashkeel(raw_line).strip()
        if not line:
            continue
        if _SALUTATION_LINE_RE.match(line):
            continue
        line = _INLINE_NOISE_RE.sub(" ", line)
        line = re.sub(r"^(?:بسم\s+الله[\s،.:؛\-]*|و?بعد\s*[:،.\-]+\s*)", "", line).strip()
        line = re.sub(r"^[\s،.:؛\-–]+", "", line).strip()
        if not line or len(line) < 3 or _SALUTATION_LINE_RE.match(line):
            continue
        kept_lines.append(line)

    cleaned = "\n".join(kept_lines)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def is_valid_clinical_sentence(text: str, is_arabic: bool) -> bool:
    s = (text or "").strip()
    if not s or _LICENSE_NOISE_RE.search(s):
        return False
    if "http://" in s.lower() or "https://" in s.lower():
        return False
    if s.endswith(":") or s.endswith("："):
        return False
    words = s.split()
    if is_arabic:
        ar_chars = len(re.findall(r"[\u0600-\u06FF]", s))
        return len(words) >= 3 and ar_chars >= 12
    en_chars = len(re.findall(r"[A-Za-z]", s))
    return len(words) >= 4 and en_chars >= 18


def ingest() -> dict[str, Any]:
    os.makedirs(OUT_DIR, exist_ok=True)
    holdout_ids: set[int] = set()
    if os.path.exists(HOLDOUT_PATH):
        with open(HOLDOUT_PATH, "r", encoding="utf-8") as f:
            holdout_ids = {int(item["row_idx"]) for item in json.load(f)}

    # 1. Clean shifaa-medical-qa.jsonl
    shifaa_raw_count = 0
    shifaa_clean_count = 0
    shifaa_ingested_docs: list[dict[str, str]] = []
    seen_shifaa: set[str] = set()

    with open(os.path.join(CORPORA_DIR, "shifaa-medical-qa.jsonl"), "r", encoding="utf-8") as f:
        for idx, line in enumerate(f):
            shifaa_raw_count += 1
            obj = json.loads(line)
            cq = clean_shifaa_text(obj.get("question", ""), is_answer=False)
            ca = clean_shifaa_text(obj.get("answer", ""), is_answer=True)
            if len(cq) < 15 or len(ca) < 45:
                continue
            if "لم تذكر ما هو سؤالك" in ca or "السؤال غير واضح" in ca[:60]:
                continue
            sig = hashlib.sha1(f"{cq}||{ca}".encode("utf-8")).hexdigest()
            if sig in seen_shifaa:
                continue
            seen_shifaa.add(sig)
            shifaa_clean_count += 1
            if idx in holdout_ids:
                continue
            cat = str(obj.get("category") or "").strip()
            sub = str(obj.get("subcategory") or "").strip()
            body = f"[{cat} / {sub}]\nالسؤال: {cq[:600]}\nالإرشاد الطبي: {ca[:1400]}".strip()
            shifaa_ingested_docs.append({
                "source_kind": "shifaa_qa",
                "category": cat,
                "subcategory": sub,
                "text": body,
                "search_text": normalize_search_text(f"{cat} {sub} {cq} {ca[:900]}"),
            })

    # 2. Clean clinical-en-ar-pairs.jsonl
    pairs_raw_count = 0
    pairs_clean_rows: list[dict[str, str]] = []
    seen_pairs: set[str] = set()

    with open(os.path.join(CORPORA_DIR, "clinical-en-ar-pairs.jsonl"), "r", encoding="utf-8") as f:
        for line in f:
            pairs_raw_count += 1
            obj = json.loads(line)
            en = _IDENTIFIERS_RE.sub(" ", str(obj.get("en") or "")).strip()
            ar = _IDENTIFIERS_RE.sub(" ", str(obj.get("ar") or "")).strip()
            en = " ".join(en.split())
            ar = " ".join(ar.split())
            if not (is_valid_clinical_sentence(en, is_arabic=False) and is_valid_clinical_sentence(ar, is_arabic=True)):
                continue
            sig = hashlib.sha1(f"{en.lower()}||{ar}".encode("utf-8")).hexdigest()
            if sig in seen_pairs:
                continue
            seen_pairs.add(sig)
            pairs_clean_rows.append({
                "source_kind": "clinical_pair",
                "category": "clinical_bilingual",
                "subcategory": "",
                "text": f"AR: {ar}\nEN: {en}",
                "search_text": normalize_search_text(f"{ar} {en}"),
                "en": en,
                "ar": ar,
            })

    # 3. Clean & recount arabic-medical-questions.jsonl (recount + dedup; answerless questions kept for stats/taxonomy only)
    ar_q_raw_count = 0
    ar_q_clean_count = 0
    seen_ar_q: set[str] = set()
    with open(os.path.join(CORPORA_DIR, "arabic-medical-questions.jsonl"), "r", encoding="utf-8") as f:
        for line in f:
            ar_q_raw_count += 1
            obj = json.loads(line)
            cq = clean_shifaa_text(obj.get("question", ""), is_answer=False)
            if len(cq) < 15 or len(cq.split()) < 3:
                continue
            nq = normalize_search_text(cq)
            if nq in seen_ar_q:
                continue
            seen_ar_q.add(nq)
            ar_q_clean_count += 1

    # 4. Clean & recount arabic-dialect-to-msa.jsonl
    dialect_raw_count = 0
    dialect_clean_count = 0
    seen_dialect: set[str] = set()
    with open(os.path.join(CORPORA_DIR, "arabic-dialect-to-msa.jsonl"), "r", encoding="utf-8") as f:
        for line in f:
            dialect_raw_count += 1
            obj = json.loads(line)
            d = " ".join(str(obj.get("dialect") or "").split())
            s = " ".join(str(obj.get("standard_arabic") or "").split())
            if not d or not s:
                continue
            sig = f"{d}||{s}"
            if sig in seen_dialect:
                continue
            seen_dialect.add(sig)
            dialect_clean_count += 1

    # Build separate SQLite FTS5 index (corpus.sqlite)
    db_path = os.path.join(OUT_DIR, "corpus.sqlite")
    tmp_db_path = db_path + ".tmp"
    if os.path.exists(tmp_db_path):
        os.remove(tmp_db_path)

    conn = sqlite3.connect(tmp_db_path)
    cur = conn.cursor()
    cur.execute("PRAGMA journal_mode=OFF;")
    cur.execute("PRAGMA synchronous=OFF;")
    cur.execute(
        """
        CREATE TABLE corpus_docs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_kind TEXT NOT NULL,
            category TEXT NOT NULL,
            subcategory TEXT NOT NULL,
            text TEXT NOT NULL,
            en_text TEXT,
            search_text TEXT NOT NULL
        )
        """
    )
    cur.execute(
        """
        CREATE VIRTUAL TABLE corpus_fts USING fts5(
            search_text,
            content='corpus_docs',
            content_rowid='id',
            detail=column,
            tokenize='unicode61 remove_diacritics 2'
        )
        """
    )

    doc_id = 0
    for doc in shifaa_ingested_docs:
        doc_id += 1
        cur.execute(
            "INSERT INTO corpus_docs (id, source_kind, category, subcategory, text, en_text, search_text) VALUES (?, ?, ?, ?, ?, NULL, ?)",
            (doc_id, doc["source_kind"], doc["category"], doc["subcategory"], doc["text"], doc["search_text"]),
        )

    for doc in pairs_clean_rows:
        doc_id += 1
        cur.execute(
            "INSERT INTO corpus_docs (id, source_kind, category, subcategory, text, en_text, search_text) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (doc_id, doc["source_kind"], doc["category"], doc["subcategory"], doc["ar"], doc["en"], doc["search_text"]),
        )

    cur.execute("INSERT INTO corpus_fts(corpus_fts) VALUES('rebuild');")

    conn.commit()
    cur.execute("INSERT INTO corpus_fts(corpus_fts) VALUES('optimize');")
    conn.commit()
    conn.execute("VACUUM;")
    conn.close()

    if os.path.exists(db_path):
        os.remove(db_path)
    os.replace(tmp_db_path, db_path)

    stats = {
        "shifaa_medical_qa": {
            "raw_rows": shifaa_raw_count,
            "cleaned_rows": shifaa_clean_count,
            "ingested_rows_excluding_holdout": len(shifaa_ingested_docs),
            "holdout_excluded": len(holdout_ids),
        },
        "arabic_medical_questions": {
            "raw_rows": ar_q_raw_count,
            "cleaned_rows": ar_q_clean_count,
            "note": "Cleaned and verified; answerless patient questions excluded from RAG answer context.",
        },
        "clinical_en_ar_pairs": {
            "raw_rows": pairs_raw_count,
            "cleaned_rows": len(pairs_clean_rows),
            "ingested_rows": len(pairs_clean_rows),
        },
        "arabic_dialect_to_msa": {
            "raw_rows": dialect_raw_count,
            "cleaned_rows": dialect_clean_count,
        },
        "total_fts_docs": doc_id,
        "sqlite_bytes": os.path.getsize(db_path),
    }

    with open(os.path.join(OUT_DIR, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)

    print("INGESTION STATS:", json.dumps(stats, ensure_ascii=False, indent=2))
    return stats


if __name__ == "__main__":
    ingest()
