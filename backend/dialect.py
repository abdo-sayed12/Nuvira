"""Colloquial Arabic to Modern Standard Arabic medical query mapper.

Uses data/corpora/arabic-dialect-to-msa.jsonl (459 phrase pairs) to map
colloquial Arabic symptoms and complaints to standard Arabic before retrieval,
preserving both forms when searching.
"""

from __future__ import annotations

import difflib
import json
import os
import re
import unicodedata
from functools import lru_cache
from typing import Any

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIALECT_PATH = os.path.join(ROOT_DIR, "data", "corpora", "arabic-dialect-to-msa.jsonl")

# Exclude generic pronouns/stopwords that should not become standalone replacement triggers
_GENERIC_STOPWORDS = {
    "في", "من", "على", "الى", "عن", "مع", "بس", "كل", "كله", "كلها",
    "هذا", "هذه", "انا", "هو", "هي", "احنا", "ابوي", "امي", "اخوي", "اختي",
    "ولدي", "بنتي", "جدي", "جدتي", "عندي", "فيني", "ما", "لا", "ولا", "كان",
    "صار", "بدي", "ابي", "ابغى", "احس", "اشعر", "عشان", "لانه", "حذف", "تغير",
}


def _norm_ar(text: str) -> str:
    s = unicodedata.normalize("NFKC", text or "").lower()
    s = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", s)
    s = re.sub(r"[أإآ]", "ا", s)
    s = s.replace("ى", "ي").replace("ة", "ه")
    s = re.sub(r"[^\w\s\u0600-\u06FF]", " ", s)
    return " ".join(s.split())


@lru_cache(maxsize=1)
def _load_dialect_rules() -> tuple[dict[str, tuple[str, str]], list[tuple[str, str, str]]]:
    """Load full-sentence pairs and extracted phrase/token dialect->MSA rules."""
    if not os.path.exists(DIALECT_PATH):
        return {}, []

    full_map: dict[str, tuple[str, str]] = {}
    phrase_rules_dict: dict[str, tuple[str, str]] = {}

    with open(DIALECT_PATH, "r", encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            d_raw = str(row.get("dialect") or "").strip()
            s_raw = str(row.get("standard_arabic") or "").strip()
            dept = str(row.get("department") or "").strip()
            d_norm = _norm_ar(d_raw)
            s_norm = _norm_ar(s_raw)
            if not d_norm or not s_norm or d_norm == s_norm:
                continue

            full_map[d_norm] = (s_raw, dept)

            d_toks = d_norm.split()
            s_toks = s_norm.split()
            sm = difflib.SequenceMatcher(None, d_toks, s_toks)
            for tag, i1, i2, j1, j2 in sm.get_opcodes():
                if tag != "replace":
                    continue
                if not (1 <= (i2 - i1) <= 3 and 1 <= (j2 - j1) <= 4):
                    continue
                src = " ".join(d_toks[i1:i2])
                dst = " ".join(s_toks[j1:j2])
                if src == dst or len(src) < 4 or len(dst) < 3:
                    continue
                if src in _GENERIC_STOPWORDS:
                    continue
                # Prefer longer/more specific phrase or keep first clean mapping
                if src not in phrase_rules_dict:
                    phrase_rules_dict[src] = (dst, dept)

    # Sort longest-first so multi-word colloquial phrases win over single tokens
    phrase_rules = sorted(
        [(src, dst, dept) for src, (dst, dept) in phrase_rules_dict.items()],
        key=lambda item: (-len(item[0].split()), -len(item[0])),
    )
    return full_map, phrase_rules


def map_dialect_query(query: str) -> dict[str, Any]:
    """Map colloquial Arabic phrases in query to Modern Standard Arabic and keep both forms."""
    original = (query or "").strip()
    if not original:
        return {
            "original": original,
            "msa_query": original,
            "combined_query": original,
            "matched": False,
            "changed": False,
            "applied_rules": [],
            "department": "",
        }

    norm_q = _norm_ar(original)
    full_map, phrase_rules = _load_dialect_rules()

    if norm_q in full_map:
        msa_exact, dept = full_map[norm_q]
        changed = _norm_ar(msa_exact) != norm_q
        combined = f"{original} {msa_exact}".strip() if changed else original
        return {
            "original": original,
            "msa_query": msa_exact,
            "combined_query": combined,
            "matched": True,
            "changed": changed,
            "applied_rules": [{"dialect": original, "standard_arabic": msa_exact}],
            "department": dept,
        }

    padded = f" {norm_q} "
    applied: list[dict[str, str]] = []
    msa_tokens_added: list[str] = []
    departments: list[str] = []
    working = padded

    for src, dst, dept in phrase_rules:
        needle = f" {src} "
        if needle in working:
            working = working.replace(needle, f" {dst} ")
            applied.append({"dialect": src, "standard_arabic": dst})
            if dst not in msa_tokens_added:
                msa_tokens_added.append(dst)
            if dept and dept not in departments:
                departments.append(dept)

    msa_query = " ".join(working.split()).strip()
    matched = len(applied) > 0
    changed = matched and msa_query != norm_q
    combined = f"{original} {' '.join(msa_tokens_added)}".strip() if changed else original

    return {
        "original": original,
        "msa_query": msa_query if changed else original,
        "combined_query": combined,
        "matched": matched,
        "changed": changed,
        "applied_rules": applied,
        "department": departments[0] if departments else "",
    }
