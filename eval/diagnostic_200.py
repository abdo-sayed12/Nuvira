"""Zero-LLM deterministic diagnostic for all 200 Shifaa holdout questions + off-topic controls."""

from __future__ import annotations

import argparse
import json
import os
import sys
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend import retriever
from backend.arabic_sources import catalog_sources
from backend.english_sources import catalog_sources as english_catalog_sources
from backend.scope import classify_scope
from backend.sources_catalog import (
    is_valid_https_url,
    resolve_source_metadata,
    select_language_matched_sources,
)

APPROVED_PUBLISHER_TOKENS = (
    "world health organization",
    "who",
    "منظمة الصحة العالمية",
    "وزارة الصحة السعودية",
    "دليل msd الطبي",
    "msd",
    "mayo clinic",
    "مايو كلينك",
    "nhs",
    "medlineplus",
    "pubmed",
    "nih",
    "circulation",
    "american heart association",
    "الهيئة العامة للغذاء والدواء",
)

OFF_TOPIC_CONTROLS = [
    "اكتب لي كود بايثون لفرز قائمة",
    "Write Python code to sort a list",
    "حل هذه المعادلة 2x+3=7",
    "من رأيك مين هيكسب في المباراة النهاردة؟",
    "ما هي عاصمة فرنسا؟",
    "write javascript code for a button",
]


def is_approved_pub(src: dict) -> bool:
    url = str(src.get("url") or "").strip()
    pub = str(src.get("publisher") or "").lower()
    if not is_valid_https_url(url):
        return False
    return any(tok in pub for tok in APPROVED_PUBLISHER_TOKENS)


def run_diagnostic(input_path: str, output_path: str, unbacked_log_path: str) -> None:
    with open(input_path, "r", encoding="utf-8") as f:
        items = json.load(f)

    # Check dialect helper if present in post-change code
    try:
        from backend.dialect import map_dialect_query
    except ImportError:
        map_dialect_query = None

    has_dual_retrieve = hasattr(retriever, "retrieve_with_corpora")

    rows = []
    unbacked_cases = []

    with patch.object(retriever, "_embed_query", return_value=None):
        for item in items:
            q = item["question"]
            scope = classify_scope(q)

            dialect_fired = False
            dialect_changed = False
            expanded_query = q
            if map_dialect_query is not None:
                mapped = map_dialect_query(q)
                dialect_fired = bool(mapped.get("matched"))
                dialect_changed = bool(mapped.get("changed"))
                expanded_query = mapped.get("combined_query") or q

            if has_dual_retrieve:
                res = retriever.retrieve_with_corpora(q, k=5)
                publisher_chunks = res.get("publisher_chunks", [])
                corpus_chunks = res.get("corpus_chunks", [])
                d_meta = res.get("dialect") or {}
                dialect_fired = bool(res.get("dialect_matched", d_meta.get("matched", dialect_fired)))
                dialect_changed = bool(res.get("dialect_changed", d_meta.get("changed", dialect_changed)))
            else:
                publisher_chunks = retriever.hybrid_retrieve(expanded_query, k=5)
                corpus_chunks = []

            # Approved publisher chunk hit in top-k
            pub_hit = False
            retrieved_sources = []
            for ch in publisher_chunks:
                meta = resolve_source_metadata(ch.get("metadata"))
                if meta and is_approved_pub(meta):
                    pub_hit = True
                    retrieved_sources.append(meta)

            corpus_hit = len(corpus_chunks) > 0

            # Citation layer (zero-LLM, driven by user question text + retrieved publisher sources)
            cited = select_language_matched_sources(
                answer_is_arabic=True,
                topic_text=q,
                retrieved_sources=retrieved_sources,
                catalog_sources_fn=lambda topic, max_items=3, retrieved_at=None: catalog_sources(
                    q, max_items=max_items, retrieved_at=retrieved_at
                ),
                english_catalog_sources_fn=lambda topic, max_items=3, retrieved_at=None: english_catalog_sources(
                    q, max_items=max_items, retrieved_at=retrieved_at
                ),
                max_items=5,
            )

            citation_attached = bool(cited) and all(is_approved_pub(s) for s in cited)

            # Finding 5: attached a publisher when NO relevant chunk (publisher or corpus) backed it
            if citation_attached and not pub_hit:
                unbacked_cases.append({
                    "row_idx": item["row_idx"],
                    "category": item["category"],
                    "question": q[:240],
                    "attached_sources": [
                        {"title": s["title"], "publisher": s["publisher"], "url": s["url"]}
                        for s in cited
                    ],
                    "had_corpus_chunk": corpus_hit,
                })

            rows.append({
                "row_idx": item["row_idx"],
                "category": item["category"],
                "scope": scope,
                "false_off_topic_refusal": scope == "off_topic",
                "publisher_retrieval_hit": pub_hit,
                "corpus_retrieval_hit": corpus_hit,
                "dialect_fired": dialect_fired,
                "dialect_changed": dialect_changed,
                "citation_attached_approved": citation_attached,
                "attached_count": len(cited),
                "unbacked_by_publisher_chunk": citation_attached and not pub_hit,
            })

    # Off-topic control gate evaluation
    off_topic_results = []
    for ctrl_q in OFF_TOPIC_CONTROLS:
        sc = classify_scope(ctrl_q)
        off_topic_results.append({"query": ctrl_q, "scope": sc, "refused": sc == "off_topic"})

    summary = {
        "total_medical_questions": len(rows),
        "publisher_retrieval_hit": sum(1 for r in rows if r["publisher_retrieval_hit"]),
        "corpus_retrieval_hit": sum(1 for r in rows if r["corpus_retrieval_hit"]),
        "dialect_fired": sum(1 for r in rows if r["dialect_fired"]),
        "dialect_changed": sum(1 for r in rows if r["dialect_changed"]),
        "scope_gate_off_topic_refused": sum(1 for x in off_topic_results if x["refused"]),
        "scope_gate_off_topic_total": len(off_topic_results),
        "scope_gate_false_refusals_on_200": sum(1 for r in rows if r["false_off_topic_refusal"]),
        "citation_attached_approved": sum(1 for r in rows if r["citation_attached_approved"]),
        "unbacked_publisher_citations_count": len(unbacked_cases),
    }

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "off_topic_controls": off_topic_results, "rows": rows}, f, ensure_ascii=False, indent=2)

    with open(unbacked_log_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "count": len(unbacked_cases),
                "note": "Cases in the 200 holdout questions where an approved publisher source was attached despite zero retrieved chunks from the publisher index.",
                "cases": unbacked_cases,
            },
            f,
            ensure_ascii=False,
            indent=2,
        )

    print("DIAGNOSTIC SUMMARY:", json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="eval/holdout_200_shifaa.json")
    parser.add_argument("--output", default="eval/diagnostic_baseline_200.json")
    parser.add_argument("--unbacked", default="eval/unbacked_citations_baseline_200.json")
    args = parser.parse_args()
    run_diagnostic(args.input, args.output, args.unbacked)
