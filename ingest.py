"""Build the vector index.

Kept at the repository root so `python ingest.py` still works; the pipeline
itself lives in backend/rag/ingest.py.
"""

from backend.rag.ingest import main

if __name__ == "__main__":
    main()
