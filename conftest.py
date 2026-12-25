"""Test configuration.

The backend requires ENVIRONMENT to be set (it refuses to start without it), so
the tests provide it before anything imports backend.config. Tests run as
"production" on purpose: that turns off the development auth fallback, which is
what makes the authentication boundary tests mean something.
"""

import os
import sys

os.environ.setdefault("ENVIRONMENT", "production")
os.environ.setdefault("SUPABASE_URL", "https://test.supabase.co")
os.environ.setdefault("SUPABASE_ANON_KEY", "test-anon-key")
os.environ.setdefault("SUPABASE_SERVICE_ROLE_KEY", "test-service-key")
os.environ.setdefault("SUPABASE_JWT_SECRET", "test-jwt-secret")
os.environ.setdefault("GROQ_API_KEY", "test-groq-key")
os.environ.setdefault("EMBEDDING_MODEL_NAME", "test-embedding-model")
os.environ.setdefault("RERANKER_MODEL_NAME", "test-reranker-model")
os.environ.setdefault(
    "HF_HOME", os.path.join(os.path.dirname(os.path.abspath(__file__)), ".hf_cache")
)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
