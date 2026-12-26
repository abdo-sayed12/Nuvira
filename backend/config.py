"""Nuvira backend configuration.

Every setting is read from the environment, optionally after loading a ``.env``
file from the repository root. This module is committed to git and holds no
secrets: copy ``.env.example`` to ``.env`` and fill in your own values.

``backend/config.example.py`` documents the same settings and can be used as a
template if you prefer editing Python over a ``.env`` file. The application
only ever imports ``backend.config``.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# The project is verified on CPython 3.10: that is the interpreter the pinned
# requirements were resolved and installed on. Older interpreters are refused
# outright; newer ones run with a warning, because the pins were not tested
# there.
VERIFIED_PYTHON = (3, 10)
if sys.version_info < VERIFIED_PYTHON:
    raise RuntimeError(
        f"Nuvira requires Python {VERIFIED_PYTHON[0]}.{VERIFIED_PYTHON[1]} or newer; "
        f"this interpreter is {sys.version.split()[0]}"
    )
if sys.version_info[:2] != VERIFIED_PYTHON:
    print(
        f"WARNING: this project is verified on Python {VERIFIED_PYTHON[0]}.{VERIFIED_PYTHON[1]}, "
        f"and this interpreter is {sys.version.split()[0]}. The pinned requirements "
        "were not tested here."
    )

BASE_DIR = Path(__file__).resolve().parent.parent

try:  # python-dotenv is optional; a plain exported environment works too
    from dotenv import load_dotenv

    load_dotenv(BASE_DIR / ".env")
except Exception:  # pragma: no cover - missing dotenv is not fatal
    pass


def _str(name: str, default: str = "") -> str:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return default
    return value


def _int(name: str, default: int) -> int:
    try:
        return int(str(os.getenv(name, "")).strip())
    except (TypeError, ValueError):
        return default


def _float(name: str, default: float) -> float:
    try:
        return float(str(os.getenv(name, "")).strip())
    except (TypeError, ValueError):
        return default


def required_env(key: str) -> str:
    """Return a mandatory environment variable, or fail closed.

    Configuration mistakes should stop the process at startup, not surface later
    as a request that quietly ran as a test user.
    """
    value = os.getenv(key)
    if not value or not value.strip():
        raise RuntimeError(
            f"CRITICAL ERROR: Mandatory environment secret {key} is missing. "
            "Application cannot start safely."
        )
    return value.strip()


# ---------------------------------------------------------------------------
# Runtime
# ---------------------------------------------------------------------------
# Required, with no default: "development" keeps the dev auth fallback in
# backend/auth_middleware.py, "production" turns it off. A server that is
# missing this value must not start as if it were a laptop.
ENVIRONMENT = required_env("ENVIRONMENT").lower()
if ENVIRONMENT not in ("development", "production"):
    raise RuntimeError(
        f"ENVIRONMENT must be 'development' or 'production', got {ENVIRONMENT!r}"
    )

# The only browser origin allowed by CORS.
FRONTEND_ORIGIN = _str("FRONTEND_ORIGIN", "http://localhost:5173")

# ---------------------------------------------------------------------------
# Supabase
# ---------------------------------------------------------------------------
SUPABASE_URL = _str("SUPABASE_URL", "")
SUPABASE_ANON_KEY = _str("SUPABASE_ANON_KEY", "")
# Server-only key. Bypasses Row Level Security: never send it to a client.
SUPABASE_SERVICE_ROLE_KEY = _str("SUPABASE_SERVICE_ROLE_KEY", "")
# Optional. Only a project that still signs user tokens with the legacy shared
# secret needs it; otherwise the project's published keys are used (see
# backend/token_verifier.py).
SUPABASE_JWT_SECRET = _str("SUPABASE_JWT_SECRET", "")

# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
GROQ_API_KEY = _str("GROQ_API_KEY", "")
LLM_MODEL_NAME = _str("LLM_MODEL_NAME", "llama-3.3-70b-versatile")
# Model used when the request carries an image.
VISION_MODEL_NAME = _str("VISION_MODEL_NAME", "qwen/qwen3.6-27b")
# Small, fast model used to rewrite Arabic answers for text-to-speech.
TTS_MODEL_NAME = _str("TTS_MODEL_NAME", "llama-3.3-70b-versatile")

# A small ONNX embedding model: no GPU, no API key, no external service, and a
# few tens of megabytes instead of the multi-gigabyte models this project used
# to load.
EMBEDDING_MODEL_NAME = _str("EMBEDDING_MODEL_NAME", "sentence-transformers/all-MiniLM-L6-v2")
# ONNX Runtime threads. One keeps resident memory down, which is what lets the
# service fit a 512 MB host.
EMBEDDING_THREADS = _int("EMBEDDING_THREADS", 1)
# Folder holding the FAISS index (data/processed/my_rag by default).
PROCESSED_DATA_DIR = _str("PROCESSED_DATA_DIR", str(BASE_DIR / "data" / "processed"))

# ---------------------------------------------------------------------------
# Retrieval limits
# ---------------------------------------------------------------------------
AI_MAX_RETRIEVAL_CHUNKS = _int("AI_MAX_RETRIEVAL_CHUNKS", 8)
AI_MAX_CONTEXT_CHARS = _int("AI_MAX_CONTEXT_CHARS", 12000)
AI_MAX_QUERY_CHARS = _int("AI_MAX_QUERY_CHARS", 6000)
AI_MAX_OUTPUT_TOKENS = _int("AI_MAX_OUTPUT_TOKENS", 2048)
AI_MAX_IMAGE_BYTES = _int("AI_MAX_IMAGE_BYTES", 5 * 1024 * 1024)

# ---------------------------------------------------------------------------
# Concurrency, timeouts and quotas
# ---------------------------------------------------------------------------
AI_MAX_CONCURRENT_REQUESTS = _int("AI_MAX_CONCURRENT_REQUESTS", 4)
AI_QUEUE_TIMEOUT_SECONDS = _int("AI_QUEUE_TIMEOUT_SECONDS", 20)
AI_PROVIDER_TIMEOUT_SECONDS = _int("AI_PROVIDER_TIMEOUT_SECONDS", 60)
AI_DAILY_REQUEST_QUOTA = _int("AI_DAILY_REQUEST_QUOTA", 200)

# ---------------------------------------------------------------------------
# Index building (backend/rag/ingest.py)
# ---------------------------------------------------------------------------
RAG_CHUNK_SIZE = _int("RAG_CHUNK_SIZE", 700)
RAG_CHUNK_OVERLAP = _int("RAG_CHUNK_OVERLAP", 150)
RAG_EMBED_BATCH_SIZE = _int("RAG_EMBED_BATCH_SIZE", 8)
RAG_INDEX_BATCH_SIZE = _int("RAG_INDEX_BATCH_SIZE", 100)


# ---------------------------------------------------------------------------
# Retrieval tuning
# ---------------------------------------------------------------------------
# Maps a condition keyword found in the query to the guideline section number
# it should be answered from (for example {"cardiovascular": "36"}). An empty
# map disables the section filter and lets every retrieved chunk through, which
# is what the retrieval code does when no condition matches.
#
# These entries are project data, not secrets: fill them in with the section
# numbers of the PDFs in data/pdfs. They are not in git history, so the map
# ships empty rather than with guessed numbers.
CONDITION_MAP: dict[str, str] = {}
