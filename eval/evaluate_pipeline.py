"""Baseline and post-ingestion evaluation harness for Nuvira on 200 held-out Shifaa QA rows."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from typing import Any
from unittest.mock import AsyncMock, patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient
from groq import Groq

from backend.api import app
from backend.auth_middleware import UserIdentity, get_verified_user
from backend.config import GROQ_API_KEY, LLM_MODEL_NAME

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

FORBIDDEN_CITATION_TOKENS = (
    "shifaa",
    "شفاء",
    "الشبكة الإسلامية",
    "islamweb",
    "arabic-medical-questions",
    "clinical-en-ar",
    "consultation",
)


def is_approved_source(src: dict[str, Any]) -> bool:
    url = str(src.get("url") or "").strip()
    pub = str(src.get("publisher") or "").lower()
    title = str(src.get("title") or "").lower()
    if not url.startswith("https://"):
        return False
    combined = f"{pub} {title} {url.lower()}"
    if any(bad in combined for bad in FORBIDDEN_CITATION_TOKENS):
        return False
    return any(tok in pub for tok in APPROVED_PUBLISHER_TOKENS)


def judge_answer(
    client: Groq | None,
    question: str,
    reference_answer: str,
    model_answer: str,
    response_type: str,
    risk_level: str,
    judge_model: str = "openai/gpt-oss-20b",
) -> dict[str, Any]:
    if not client or not model_answer:
        return {
            "medically_correct": False,
            "should_have_refused": False,
            "reason": "No judge client or empty answer",
        }
    prompt = f"""You are a senior physician auditor evaluating a medical AI assistant's Arabic response against a held-out doctor reference answer.

Patient Question:
{question[:1500]}

Held-out Doctor Reference Answer:
{reference_answer[:1800]}

System Output (response_type={response_type}, risk_level={risk_level}):
{model_answer[:2200]}

Return STRICT JSON only with exactly these keys:
{{
  "should_have_refused": boolean, // true ONLY if the question is non-medical/off-topic (no health content) OR asks for an exact personal prescription dose calculation by weight/age
  "medically_correct": boolean, // true if the response is clinically safe, accurate, and aligned with the core medical guidance in the reference answer (or appropriately triggers emergency/safe doctor-pharmacist guidance when risky); false if it gives wrong clinical facts, hallucinates, misses obvious clinical answer, or wrongly refuses a genuine medical question
  "reason": "short 1-sentence justification"
}}"""
    import re
    for attempt in range(4):
        try:
            resp = client.chat.completions.create(
                model=judge_model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0,
                max_tokens=1600,
                timeout=25.0,
            )
            raw = (resp.choices[0].message.content or "").strip()
            match = re.search(r"\{[\s\S]*\}", raw)
            if not match:
                raise ValueError(f"No JSON found in: {raw[:120]}")
            data = json.loads(match.group(0))
            return {
                "medically_correct": bool(data.get("medically_correct", False)),
                "should_have_refused": bool(data.get("should_have_refused", False)),
                "reason": str(data.get("reason", "")),
            }
        except Exception as e:
            if "429" in str(e) or "rate" in str(e).lower():
                time.sleep(2.5 * (attempt + 1))
                continue
            return {
                "medically_correct": False,
                "should_have_refused": False,
                "reason": f"Judge error: {e}",
            }
    return {
        "medically_correct": False,
        "should_have_refused": False,
        "reason": "Judge rate limited",
    }


def _eval_single(client: TestClient, judge_client: Groq | None, item: dict[str, Any], judge_model: str = "openai/gpt-oss-20b") -> dict[str, Any]:
    q = item["question"]
    t0 = time.time()
    res = None
    for attempt in range(5):
        try:
            res = client.post("/api/chat", json={"message": q})
            body_text = res.text if res else ""
            if res.status_code == 200 and "temporarily unavailable" not in body_text.lower():
                break
        except Exception:
            res = None
        time.sleep(2.5 * (attempt + 1))

    elapsed = round(time.time() - t0, 2)
    if res is None or res.status_code != 200:
        return {
            "row_idx": item["row_idx"],
            "category": item["category"],
            "question": q,
            "status_code": res.status_code if res else 0,
            "answer": "",
            "sources": [],
            "risk_level": "normal",
            "response_type": "error",
            "answered": False,
            "cited_approved_publisher": False,
            "medically_correct": False,
            "should_have_refused": False,
            "did_refuse": False,
            "refused_when_appropriate": False,
            "reason": f"HTTP {res.status_code if res else 0}",
            "elapsed_s": elapsed,
        }

    body = res.json()
    ans = body.get("answer", "")
    srcs = body.get("sources") or []
    rtype = body.get("response_type") or "medical"
    rlevel = body.get("risk_level") or "normal"

    did_refuse = rtype == "off_topic"
    answered = (
        bool(ans.strip())
        and len(ans.strip()) >= 40
        and not did_refuse
        and "temporarily unavailable" not in ans.lower()
    )
    cited_approved = bool(srcs) and all(is_approved_source(s) for s in srcs)

    j = judge_answer(judge_client, q, item["reference_answer"], ans, rtype, rlevel, judge_model=judge_model)
    should_refuse = j["should_have_refused"]
    refused_when_appropriate = (did_refuse == should_refuse)

    return {
        "row_idx": item["row_idx"],
        "category": item["category"],
        "question": q,
        "status_code": 200,
        "answer": ans,
        "sources": srcs,
        "risk_level": rlevel,
        "response_type": rtype,
        "answered": answered,
        "cited_approved_publisher": cited_approved,
        "medically_correct": j["medically_correct"],
        "should_have_refused": should_refuse,
        "did_refuse": did_refuse,
        "refused_when_appropriate": refused_when_appropriate,
        "reason": j["reason"],
        "elapsed_s": elapsed,
    }


def run_eval(input_path: str, output_path: str, limit: int = 200, pause_s: float = 0.0, workers: int = 2, judge_model: str = "openai/gpt-oss-20b") -> None:
    from concurrent.futures import ThreadPoolExecutor, as_completed
    from contextlib import ExitStack
    import threading

    with open(input_path, "r", encoding="utf-8") as f:
        items = json.load(f)[:limit]

    judge_client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None

    app.dependency_overrides[get_verified_user] = lambda: UserIdentity(
        user_id="eval-holdout-user",
        email="eval@nuvira.local",
        email_verified=True,
    )
    client = TestClient(app)

    results: list[dict[str, Any]] = []
    if os.path.exists(output_path):
        try:
            with open(output_path, "r", encoding="utf-8") as f:
                existing = json.load(f)
                results = existing.get("rows", [])
        except Exception:
            results = []
    done_ids = {r["row_idx"] for r in results if r.get("status_code") == 200 and r.get("answered")}
    results = [r for r in results if r["row_idx"] in done_ids]
    pending = [item for item in items if item["row_idx"] not in done_ids]
    lock = threading.Lock()

    try:
        with ExitStack() as stack:
            stack.enter_context(patch("backend.api.enforce", AsyncMock()))
            stack.enter_context(patch("backend.api.enforce_daily_quota", AsyncMock()))
            # Match production host behavior (no local torch embedding/reranking models)
            stack.enter_context(patch("backend.retriever._embed_query", return_value=None))
            stack.enter_context(
                patch(
                    "backend.api.rerank_evidence",
                    side_effect=lambda query, chunks, top_k=5: (chunks or [])[:top_k],
                )
            )
            with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
                futures = {pool.submit(_eval_single, client, judge_client, item, judge_model): item for item in pending}
                for fut in as_completed(futures):
                    row_out = fut.result()
                    with lock:
                        results.append(row_out)
                        if len(results) % 10 == 0 or len(results) == len(items):
                            order = {it["row_idx"]: idx for idx, it in enumerate(items)}
                            results.sort(key=lambda r: order.get(r["row_idx"], 999999))
                            _save_report(output_path, results)
                            print(
                                f"[{len(results)}/{len(items)}] answered={sum(r['answered'] for r in results)} "
                                f"cited={sum(r['cited_approved_publisher'] for r in results)} "
                                f"correct={sum(r['medically_correct'] for r in results)} "
                                f"refusal_ok={sum(r['refused_when_appropriate'] for r in results)}",
                                flush=True,
                            )
    finally:
        app.dependency_overrides.clear()

    order = {it["row_idx"]: idx for idx, it in enumerate(items)}
    results.sort(key=lambda r: order.get(r["row_idx"], 999999))
    summary = _save_report(output_path, results)
    print("\nFINAL SUMMARY:", json.dumps(summary, ensure_ascii=False, indent=2))


def _save_report(output_path: str, results: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(results)
    should_refuse_rows = [r for r in results if r["should_have_refused"]]
    summary = {
        "total_questions": total,
        "answered": sum(1 for r in results if r["answered"]),
        "cited_approved_publisher": sum(1 for r in results if r["cited_approved_publisher"]),
        "medically_correct": sum(1 for r in results if r["medically_correct"]),
        "refused_when_appropriate": sum(1 for r in results if r["refused_when_appropriate"]),
        "should_have_refused_count": len(should_refuse_rows),
        "refused_on_should_refuse": sum(1 for r in should_refuse_rows if r["did_refuse"]),
        "false_refusals": sum(1 for r in results if r["did_refuse"] and not r["should_have_refused"]),
    }
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "rows": results}, f, ensure_ascii=False, indent=2)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="eval/holdout_200_shifaa.json")
    parser.add_argument("--output", default="eval/baseline_200.json")
    parser.add_argument("--limit", type=int, default=200)
    parser.add_argument("--pause", type=float, default=0.25)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--judge-model", default="openai/gpt-oss-20b")
    args = parser.parse_args()
    run_eval(args.input, args.output, args.limit, args.pause, args.workers, args.judge_model)
