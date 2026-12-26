"""Migrate existing data/processed/my_rag (2,617 WHO/AHA chunks) into Supabase pgvector.

Supports:
  1. Direct HTTPS upsert to Supabase REST API when SUPABASE_SERVICE_ROLE_KEY is set.
  2. Batched SQL export (--emit-sql-dir) for loading via Supabase MCP execute_sql / psql.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

import faiss
import httpx

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from backend.config import PROCESSED_DATA_DIR, SUPABASE_URL
from backend.sources_catalog import resolve_source_metadata

MY_RAG_DIR = os.path.join(PROCESSED_DATA_DIR, "my_rag")


def _esc_sql(value: str) -> str:
    return (value or "").replace("\x00", "").replace("'", "''")


def build_records() -> list[dict]:
    index_path = os.path.join(MY_RAG_DIR, "index.faiss")
    meta_path = os.path.join(MY_RAG_DIR, "metadata.json")
    idx = faiss.read_index(index_path)
    with open(meta_path, "r", encoding="utf-8") as f:
        metadata_store = json.load(f)

    records: list[dict] = []
    for i, item in enumerate(metadata_store):
        vec = idx.reconstruct(i)
        vec_list = [round(float(x), 6) for x in vec]
        raw_meta = dict(item.get("metadata") or {})
        resolved = resolve_source_metadata(raw_meta) or {}
        text = str(item.get("text") or "").replace("\x00", "")
        ext_id = f"my_rag:{i}:{hashlib.sha1(text.encode('utf-8')).hexdigest()[:12]}"
        records.append({
            "source_key": "my_rag",
            "external_id": ext_id,
            "title": str(resolved.get("title") or raw_meta.get("title") or ""),
            "publisher": str(resolved.get("publisher") or raw_meta.get("publisher") or ""),
            "url": str(resolved.get("url") or raw_meta.get("url") or ""),
            "language": "en",
            "citable": True,
            "content": text,
            "metadata": raw_meta,
            "embedding": "[" + ",".join(f"{x:.6f}" for x in vec_list) + "]",
        })
    return records


def emit_sql_batches(
    out_dir: str,
    max_batch_bytes: int = 1_350_000,
    max_rows: int = 140,
    sample_limit: int = 0,
) -> list[str]:
    os.makedirs(out_dir, exist_ok=True)
    records = build_records()
    if sample_limit > 0:
        by_url: dict[str, list[dict]] = {}
        for r in records:
            by_url.setdefault(r["url"], []).append(r)
        sampled: list[dict] = []
        per_url = max(1, sample_limit // max(1, len(by_url)))
        for items in by_url.values():
            step = max(1, len(items) // per_url)
            sampled.extend(items[::step][:per_url])
        records = sampled[:sample_limit]
    files: list[str] = []
    cur: list[str] = []
    cur_bytes = 0

    def _flush(batch_idx: int) -> None:
        if not cur:
            return
        sql = (
            "INSERT INTO public.medical_chunks "
            "(source_key, external_id, title, publisher, url, language, citable, content, metadata, embedding) VALUES\n"
            + ",\n".join(cur)
            + "\nON CONFLICT (external_id) DO NOTHING;"
        )
        path = os.path.join(out_dir, f"batch_{batch_idx:02d}.sql")
        with open(path, "w", encoding="utf-8") as f:
            f.write(sql)
        files.append(path)

    for rec in records:
        row_sql = (
            f"('{_esc_sql(rec['source_key'])}',"
            f"'{_esc_sql(rec['external_id'])}',"
            f"'{_esc_sql(rec['title'])}',"
            f"'{_esc_sql(rec['publisher'])}',"
            f"'{_esc_sql(rec['url'])}',"
            f"'{_esc_sql(rec['language'])}',"
            f"{'true' if rec['citable'] else 'false'},"
            f"'{_esc_sql(rec['content'])}',"
            f"'{_esc_sql(json.dumps(rec['metadata'], ensure_ascii=False))}'::jsonb,"
            f"'{rec['embedding']}'::extensions.halfvec(1024))"
        )
        rb = len(row_sql.encode("utf-8")) + 4
        if cur and (cur_bytes + rb > max_batch_bytes or len(cur) >= max_rows):
            _flush(len(files) + 1)
            cur = []
            cur_bytes = 0
        cur.append(row_sql)
        cur_bytes += rb

    if cur:
        _flush(len(files) + 1)

    print(f"Generated {len(files)} SQL batches for {len(records)} my_rag chunks in {out_dir}")
    return files


def upload_via_rest(batch_size: int = 100) -> None:
    service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not SUPABASE_URL or not service_key:
        raise RuntimeError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required for REST upload.")

    records = build_records()
    headers = {
        "apikey": service_key,
        "Authorization": f"Bearer {service_key}",
        "Content-Type": "application/json",
        "Prefer": "resolution=ignore-duplicates",
    }
    endpoint = f"{SUPABASE_URL.rstrip('/')}/rest/v1/medical_chunks"
    uploaded = 0
    with httpx.Client(timeout=30.0) as client:
        for idx in range(0, len(records), batch_size):
            batch = records[idx : idx + batch_size]
            resp = client.post(endpoint, json=batch, headers=headers)
            resp.raise_for_status()
            uploaded += len(batch)
            print(f"Uploaded {uploaded}/{len(records)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--emit-sql-dir", default="")
    parser.add_argument("--sample-limit", type=int, default=0)
    parser.add_argument("--max-batch-bytes", type=int, default=1_350_000)
    args = parser.parse_args()
    if args.emit_sql_dir:
        emit_sql_batches(
            args.emit_sql_dir,
            max_batch_bytes=args.max_batch_bytes,
            sample_limit=args.sample_limit,
        )
    else:
        upload_via_rest()
