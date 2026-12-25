"""Build the vector index from the PDFs in data/pdfs.

Chunking and embedding are plain Python: pypdf for text, a word-based splitter
for chunks, fastembed for vectors, faiss for the index. No document framework
and no model larger than a few tens of megabytes.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass

from backend import config
from backend.rag.index_store import FaissIndex

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

_WHITESPACE = re.compile(r"[ \t]+")


@dataclass(frozen=True)
class IngestResult:
    pages: int
    chunks: int
    index_dir: str


def read_pdf_pages(pdf_folder: str) -> list[dict]:
    """Every page of every PDF, as text with its source file and page number."""
    import pypdf

    pages: list[dict] = []
    for filename in sorted(os.listdir(pdf_folder)):
        if not filename.lower().endswith(".pdf"):
            continue
        path = os.path.join(pdf_folder, filename)
        try:
            reader = pypdf.PdfReader(path)
        except Exception as error:
            print(f"Skipping {filename}: {error}")
            continue
        for number, page in enumerate(reader.pages, start=1):
            try:
                text = page.extract_text() or ""
            except Exception:
                text = ""
            text = _WHITESPACE.sub(" ", text).strip()
            if text:
                pages.append({"source": filename, "page": number, "text": text})
    return pages


def split_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    """Pack words into chunks of about chunk_size characters, overlapping by
    about `overlap` characters so a sentence cut in half still appears whole in
    one of them."""
    words = text.split()
    if not words:
        return []

    chunks: list[str] = []
    current: list[str] = []
    length = 0

    for word in words:
        current.append(word)
        length += len(word) + 1
        if length >= chunk_size:
            chunks.append(" ".join(current))
            carry: list[str] = []
            carried = 0
            for previous in reversed(current):
                carried += len(previous) + 1
                if carried > overlap:
                    break
                carry.insert(0, previous)
            current = carry
            length = sum(len(word) + 1 for word in current)

    if current and (not chunks or " ".join(current) != chunks[-1]):
        chunks.append(" ".join(current))
    return chunks


def build_index(pdf_folder: str | None = None, index_dir: str | None = None) -> IngestResult:
    from fastembed import TextEmbedding

    pdf_folder = pdf_folder or os.path.join(BASE_DIR, "data", "pdfs")
    index_dir = index_dir or os.path.join(config.PROCESSED_DATA_DIR, "my_rag")

    print(f"1. Reading PDFs from {pdf_folder}")
    pages = read_pdf_pages(pdf_folder)
    print(f"-> {len(pages)} pages with text")

    print("2. Splitting into chunks")
    chunks: list[dict] = []
    for page in pages:
        for piece in split_text(page["text"], config.RAG_CHUNK_SIZE, config.RAG_CHUNK_OVERLAP):
            chunks.append(
                {
                    "text": piece,
                    "metadata": {"source": page["source"], "page": page["page"]},
                }
            )
    print(f"-> {len(chunks)} chunks")

    print(f"3. Embedding with {config.EMBEDDING_MODEL_NAME}")
    embedder = TextEmbedding(
        model_name=config.EMBEDDING_MODEL_NAME, threads=config.EMBEDDING_THREADS
    )
    vectors = list(
        embedder.embed(
            [chunk["text"] for chunk in chunks],
            batch_size=config.RAG_EMBED_BATCH_SIZE,
        )
    )
    print(f"-> {len(vectors)} vectors of {len(vectors[0])} dimensions")

    print("4. Writing the index")
    FaissIndex.build(vectors, chunks).save(index_dir)
    print(f"-> {index_dir}")

    return IngestResult(pages=len(pages), chunks=len(chunks), index_dir=index_dir)


def main() -> None:
    result = build_index()
    print(f"Done: {result.chunks} chunks from {result.pages} pages in {result.index_dir}")
