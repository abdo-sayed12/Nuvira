"""Build the FAISS index from the PDFs in data/pdfs.

Every size that used to be a literal in this pipeline (chunk size, overlap,
embedding batch, index batch) now comes from configuration, so the same values
are used here and at query time.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from backend import config

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@dataclass(frozen=True)
class IngestResult:
    pages: int
    chunks: int
    index_dir: str


def build_index(pdf_folder: str | None = None, index_dir: str | None = None) -> IngestResult:
    """Read every PDF in `pdf_folder` and (re)write the vector index."""
    from langchain_community.document_loaders import PyPDFDirectoryLoader
    from langchain_community.embeddings import HuggingFaceEmbeddings
    from langchain_community.vectorstores import FAISS
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    pdf_folder = pdf_folder or os.path.join(BASE_DIR, "data", "pdfs")
    index_dir = index_dir or os.path.join(config.PROCESSED_DATA_DIR, "my_rag")

    print(f"1. Reading PDFs from {pdf_folder}")
    docs = PyPDFDirectoryLoader(pdf_folder).load()
    print(f"-> {len(docs)} pages")

    print("2. Splitting into chunks")
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=config.RAG_CHUNK_SIZE,
        chunk_overlap=config.RAG_CHUNK_OVERLAP,
        separators=["\n\n", "\n", ".", " ", ""],
    )
    chunks = splitter.split_documents(docs)
    print(f"-> {len(chunks)} chunks")

    print("3. Embedding")
    embeddings = HuggingFaceEmbeddings(
        model_name=config.EMBEDDING_MODEL_NAME,
        encode_kwargs={"batch_size": config.RAG_EMBED_BATCH_SIZE},
    )

    print("4. Building the index")
    vectorstore = None
    for start in range(0, len(chunks), config.RAG_INDEX_BATCH_SIZE):
        batch = chunks[start : start + config.RAG_INDEX_BATCH_SIZE]
        print(f"-> {start}..{start + len(batch)}")
        batch_store = FAISS.from_documents(batch, embeddings)
        if vectorstore is None:
            vectorstore = batch_store
        else:
            vectorstore.merge_from(batch_store)
        vectorstore.save_local(index_dir)

    return IngestResult(pages=len(docs), chunks=len(chunks), index_dir=index_dir)


def main() -> None:
    result = build_index()
    print(f"Done: {result.chunks} chunks written to {result.index_dir}")
