import os
from dotenv import load_dotenv

load_dotenv()

# Supabase
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY")

# Groq
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
LLM_MODEL_NAME = "openai/gpt-oss-120b"

# AI Limits & Timeouts
AI_MAX_CONCURRENT_REQUESTS = 10
AI_MAX_QUERY_CHARS = 2000
AI_PROVIDER_TIMEOUT_SECONDS = 30.0
AI_QUEUE_TIMEOUT_SECONDS = 15.0
AI_DAILY_REQUEST_QUOTA = 100
AI_MAX_RETRIEVAL_CHUNKS = 5
AI_MAX_CONTEXT_CHARS = 15000
AI_MAX_IMAGE_BYTES = 5 * 1024 * 1024 # 5 MB
AI_MAX_OUTPUT_TOKENS = 4000

# Retriever Models
EMBEDDING_MODEL_NAME = "BAAI/bge-large-en-v1.5"
RERANKER_MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L-6-v2"

# Paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROCESSED_DATA_DIR = os.path.join(BASE_DIR, "data", "processed")

# Specific logic mappings
CONDITION_MAP = {
    "hypertension": "1",
    "diabetes": "2"
}
