<<<<<<< HEAD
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

# --- Security ----------------------------------------------------------------
# The development auth fallback is opt-in: it needs ALLOW_DEV_FALLBACK=true and
# an ENVIRONMENT other than "production". Every use is logged as a warning.
ALLOW_DEV_FALLBACK = _str("ALLOW_DEV_FALLBACK", "").lower() == "true"
# Comma-separated proxies whose X-Forwarded-For we trust. Empty means "trust no
# proxy" and use the socket address, which is the safe default.
TRUSTED_PROXY_IPS = _str("TRUSTED_PROXY_IPS", "")

# --- Supabase ----------------------------------------------------------------
SUPABASE_URL = _str("SUPABASE_URL", "")
SUPABASE_ANON_KEY = _str("SUPABASE_ANON_KEY", "")
SUPABASE_SERVICE_ROLE_KEY = _str("SUPABASE_SERVICE_ROLE_KEY", "")  # server only
# Optional: only for a project that still signs tokens with the legacy shared
# secret. Without it, tokens are verified against the project's published keys.
SUPABASE_JWT_SECRET = _str("SUPABASE_JWT_SECRET", "")

# --- Models ------------------------------------------------------------------
GROQ_API_KEY = _str("GROQ_API_KEY", "")
LLM_MODEL_NAME = _str("LLM_MODEL_NAME", "qwen/qwen3.6-27b")
VISION_MODEL_NAME = _str("VISION_MODEL_NAME", "qwen/qwen3.6-27b")
TTS_MODEL_NAME = _str("TTS_MODEL_NAME", "llama-3.3-70b-versatile")
EMBEDDING_MODEL_NAME = _str("EMBEDDING_MODEL_NAME", "sentence-transformers/all-MiniLM-L6-v2")
EMBEDDING_THREADS = _int("EMBEDDING_THREADS", 1)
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
=======
"""
إعدادات Nuvira — ملف مثال (EXAMPLE)
Nuvira backend configuration — EXAMPLE FILE.

انسخ هذا الملف باسم config.py قبل تشغيل الباك إند:
    cp backend/config.example.py backend/config.py

Copy this file to backend/config.py before starting the backend:

    cp backend/config.example.py backend/config.py

backend/config.py is git-ignored on purpose: it holds real keys and must never
be committed. Every name defined below is imported somewhere in the backend, so
config.py has to define all of them — that is why a fresh clone cannot import
the backend until you copy this file.

Secrets are read from the environment when it provides them, so you can keep
them out of the file entirely (recommended on a server). The value after the
comma is only a local-development default.
"""

import os

# ---------------------------------------------------------------------------
# Repo root, so paths below work no matter which directory you start from.
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---------------------------------------------------------------------------
# LLM provider (Groq)
#   GROQ_API_KEY     read by backend/generator.py and by the /api/tts endpoint.
#   LLM_MODEL_NAME   model used for answers and query translation.
# ---------------------------------------------------------------------------
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "gsk_your_actual_api_key_here")
LLM_MODEL_NAME = os.getenv("LLM_MODEL_NAME", "qwen/qwen3.6-27b")

# ---------------------------------------------------------------------------
# Supabase (authentication + chat history)
#   SUPABASE_URL       project URL, e.g. https://xxxxx.supabase.co
#   SUPABASE_ANON_KEY  the public anon key (safe in a browser, still not public)
# Both are read by backend/api.py. Empty values mean "not configured": the
# readiness probe answers 503 and the session endpoints refuse to run.
# ---------------------------------------------------------------------------
SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY", "")

# ---------------------------------------------------------------------------
# AI request limits (integers)
#   AI_MAX_CONCURRENT_REQUESTS  how many answers may be generated at once.
#   AI_MAX_QUERY_CHARS          longest accepted user question.
#   AI_PROVIDER_TIMEOUT_SECONDS how long one model call may take.
#   AI_QUEUE_TIMEOUT_SECONDS    how long a request may wait for a free slot.
#   AI_DAILY_REQUEST_QUOTA      answers one user may request per day.
#   AI_MAX_RETRIEVAL_CHUNKS     chunks retrieved from the index per question.
#   AI_MAX_CONTEXT_CHARS        context sent to the model.
#   AI_MAX_IMAGE_BYTES          largest image accepted with a question.
#   AI_MAX_OUTPUT_TOKENS        longest generated answer.
# ---------------------------------------------------------------------------
AI_MAX_CONCURRENT_REQUESTS = int(os.getenv("AI_MAX_CONCURRENT_REQUESTS", "4"))
AI_MAX_QUERY_CHARS = int(os.getenv("AI_MAX_QUERY_CHARS", "2000"))
AI_PROVIDER_TIMEOUT_SECONDS = int(os.getenv("AI_PROVIDER_TIMEOUT_SECONDS", "30"))
AI_QUEUE_TIMEOUT_SECONDS = int(os.getenv("AI_QUEUE_TIMEOUT_SECONDS", "10"))
AI_DAILY_REQUEST_QUOTA = int(os.getenv("AI_DAILY_REQUEST_QUOTA", "200"))
AI_MAX_RETRIEVAL_CHUNKS = int(os.getenv("AI_MAX_RETRIEVAL_CHUNKS", "5"))
AI_MAX_CONTEXT_CHARS = int(os.getenv("AI_MAX_CONTEXT_CHARS", "8000"))
AI_MAX_IMAGE_BYTES = int(os.getenv("AI_MAX_IMAGE_BYTES", "5000000"))
AI_MAX_OUTPUT_TOKENS = int(os.getenv("AI_MAX_OUTPUT_TOKENS", "1500"))

# ---------------------------------------------------------------------------
# Retrieval (RAG) — read by backend/retriever.py and ingest.py
#   EMBEDDING_MODEL_NAME  sentence-transformers model used for the index.
#   RERANKER_MODEL_NAME   cross-encoder used to reorder retrieved chunks.
#   PROCESSED_DATA_DIR    folder holding my_rag/index.faiss.
# ---------------------------------------------------------------------------
EMBEDDING_MODEL_NAME = os.getenv("EMBEDDING_MODEL_NAME", "BAAI/bge-m3")
RERANKER_MODEL_NAME = os.getenv("RERANKER_MODEL_NAME", "BAAI/bge-reranker-base")
PROCESSED_DATA_DIR = os.getenv(
    "PROCESSED_DATA_DIR", os.path.join(BASE_DIR, "data", "processed")
)

# Condition keyword -> WHO section number, used to steer retrieval.
CONDITION_MAP = {
    "stroke": "3.1",
    "spinal cord": "3.2",
    "amputation": "3.3",
    "fracture": "3.4",
    "low back pain": "3.5",
    "copd": "3.6",
    "cardiac": "3.7",
    "burns": "3.8",
}


# ===========================================================================
# Environment variables read straight from the process environment
# ===========================================================================
# These are NOT read from config.py: the code calls os.getenv() for them on
# every request (see backend/security_config.py, backend/auth_middleware.py,
# backend/api.py, backend/authorization.py). Set them in the shell, in a
# systemd unit, or in the hosting panel's environment section.
#
# ENVIRONMENT
#     "production" turns on production behaviour:
#       - session cookies get the Secure flag (backend/api.py);
#       - the development auth fallback is refused outright;
#     anything else (the default is "development") is treated as a dev setup.
#     Set this to production on the real server. Nothing else switches the
#     cookie flag or blocks the fallback.
#
# ALLOW_DEV_FALLBACK
#     Set it to exactly "true" to let a request with a missing or invalid token
#     be authenticated as "dev-fallback-user-1234". Every such request logs a
#     warning.
#     Why it exists: the Flutter client (nuvira_mobile) sends no Authorization
#     header to /api/chat, so without this flag it cannot talk to the backend.
#     NEVER set it in production: with it on, every anonymous request counts as
#     a logged-in user. It is ignored when ENVIRONMENT is production anyway,
#     but leave it unset so the intent is obvious.
#
# TRUSTED_PROXY_IPS
#     Comma-separated IPs and/or CIDR ranges of your own reverse proxy, for
#     example "127.0.0.1" or "127.0.0.1,10.0.0.0/8". Only requests that arrive
#     from these addresses may set X-Forwarded-For, and only then is that
#     header used as the client address for rate limiting.
#     Leave it unset when the app is reachable directly: an unset value means
#     no forwarded header is ever trusted.
#
# SUPABASE_JWT_SECRET
#     Supabase project JWT secret (Dashboard -> Project Settings -> API). Used
#     to verify access tokens. Without it every authenticated endpoint answers
#     500 "Server authentication not configured".
#
# SUPABASE_SERVICE_ROLE_KEY
#     Supabase service_role key. Used server-side only, to read/write
#     conversations, messages and feedback and to check conversation ownership
#     (backend/api.py, backend/authorization.py). Never ship it to a client.
#     If it is unset, chat history is simply not saved.
#
# FRONTEND_ORIGIN
#     The exact origin allowed by CORS, default http://localhost:5173, e.g.
#     https://nuviraai.vercel.app in production. One origin only: requests from
#     any other origin are refused by the browser.
#
# SUPABASE_URL / SUPABASE_ANON_KEY / GROQ_API_KEY and the AI_* limits
#     Also read from the environment by the constants above, so the environment
#     wins over the defaults written in this file.
# ===========================================================================
>>>>>>> origin/security-fixes
