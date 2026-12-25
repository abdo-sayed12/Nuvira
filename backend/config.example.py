"""Reference copy of backend/config.py.

The application imports ``backend.config``, which reads every value from the
environment (and from a ``.env`` file at the repository root). This file is a
readable list of the same settings with their defaults, useful when you want to
see what can be tuned without opening the code.

To override anything, add the variable to your ``.env`` (see ``.env.example``)
or export it before starting the server. Never commit real keys.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Verified interpreter: CPython 3.10. backend/config.py refuses anything older.
VERIFIED_PYTHON = (3, 10)

BASE_DIR = Path(__file__).resolve().parent.parent

try:
    from dotenv import load_dotenv

    load_dotenv(BASE_DIR / ".env")
except Exception:  # pragma: no cover
    pass


def _str(name: str, default: str = "") -> str:
    value = os.getenv(name)
    return default if value is None or value.strip() == "" else value


def _int(name: str, default: int) -> int:
    try:
        return int(str(os.getenv(name, "")).strip())
    except (TypeError, ValueError):
        return default


# --- Runtime -----------------------------------------------------------------
# Required. "development" | "production". The backend refuses to start without it.
ENVIRONMENT = os.environ["ENVIRONMENT"].lower()
FRONTEND_ORIGIN = _str("FRONTEND_ORIGIN", "http://localhost:5173")

# --- Supabase ----------------------------------------------------------------
SUPABASE_URL = _str("SUPABASE_URL", "")
SUPABASE_ANON_KEY = _str("SUPABASE_ANON_KEY", "")
SUPABASE_SERVICE_ROLE_KEY = _str("SUPABASE_SERVICE_ROLE_KEY", "")  # server only
SUPABASE_JWT_SECRET = _str("SUPABASE_JWT_SECRET", "")

# --- Models ------------------------------------------------------------------
GROQ_API_KEY = _str("GROQ_API_KEY", "")
LLM_MODEL_NAME = _str("LLM_MODEL_NAME", "qwen/qwen3.6-27b")
VISION_MODEL_NAME = _str("VISION_MODEL_NAME", "qwen/qwen3.6-27b")
TTS_MODEL_NAME = _str("TTS_MODEL_NAME", "llama-3.3-70b-versatile")
EMBEDDING_MODEL_NAME = _str("EMBEDDING_MODEL_NAME", "Qwen/Qwen3-Embedding-0.6B")
RERANKER_MODEL_NAME = _str("RERANKER_MODEL_NAME", "BAAI/bge-reranker-base")
PROCESSED_DATA_DIR = _str("PROCESSED_DATA_DIR", str(BASE_DIR / "data" / "processed"))

# --- Limits ------------------------------------------------------------------
AI_MAX_RETRIEVAL_CHUNKS = _int("AI_MAX_RETRIEVAL_CHUNKS", 8)
AI_MAX_CONTEXT_CHARS = _int("AI_MAX_CONTEXT_CHARS", 12000)
AI_MAX_QUERY_CHARS = _int("AI_MAX_QUERY_CHARS", 6000)
AI_MAX_OUTPUT_TOKENS = _int("AI_MAX_OUTPUT_TOKENS", 2048)
AI_MAX_IMAGE_BYTES = _int("AI_MAX_IMAGE_BYTES", 5 * 1024 * 1024)
AI_MAX_CONCURRENT_REQUESTS = _int("AI_MAX_CONCURRENT_REQUESTS", 4)
AI_QUEUE_TIMEOUT_SECONDS = _int("AI_QUEUE_TIMEOUT_SECONDS", 20)
AI_PROVIDER_TIMEOUT_SECONDS = _int("AI_PROVIDER_TIMEOUT_SECONDS", 60)
AI_DAILY_REQUEST_QUOTA = _int("AI_DAILY_REQUEST_QUOTA", 200)

# --- Index building ----------------------------------------------------------
RAG_CHUNK_SIZE = _int("RAG_CHUNK_SIZE", 700)
RAG_CHUNK_OVERLAP = _int("RAG_CHUNK_OVERLAP", 150)
RAG_EMBED_BATCH_SIZE = _int("RAG_EMBED_BATCH_SIZE", 8)
RAG_INDEX_BATCH_SIZE = _int("RAG_INDEX_BATCH_SIZE", 100)

# --- Retrieval tuning --------------------------------------------------------
# Condition keyword -> guideline section number, e.g. {"cardiovascular": "36"}.
# Empty means "do not filter by section".
CONDITION_MAP: dict[str, str] = {}
