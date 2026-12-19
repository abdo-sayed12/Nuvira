import os
import json
import hashlib
import faiss
from langchain_community.document_loaders import PyPDFDirectoryLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings import HuggingFaceEmbeddings
from backend.config import PROCESSED_DATA_DIR, EMBEDDING_MODEL_NAME

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PDF_FOLDER = os.path.join(BASE_DIR, "data", "pdfs")
DB_PATH = os.path.join(PROCESSED_DATA_DIR, "my_rag")

os.makedirs(DB_PATH, exist_ok=True)

print("1. بدأ تحميل ملفات الـ PDF...")
loader = PyPDFDirectoryLoader(PDF_FOLDER)
docs = loader.load()
print(f"-> تم قراءة {len(docs)} صفحة.")

print("\n2. جاري التقطيع (Chunking)...")
text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=700,
    chunk_overlap=150,
    separators=["\n\n", "\n", ".", " ", ""]
)
chunks = text_splitter.split_documents(docs)
print(f"-> تم تقطيع الملفات إلى {len(chunks)} فقرة (Chunk).")

print("\n3. جاري التحويل الرقمي (Embedding)...")
embeddings_model = HuggingFaceEmbeddings(
    model_name=EMBEDDING_MODEL_NAME,
    encode_kwargs={'batch_size': 16}
)

texts = [chunk.page_content for chunk in chunks]
metadatas = [chunk.metadata for chunk in chunks]

# Get dense vectors
print("-> جاري توليد المتجهات...")
vectors = embeddings_model.embed_documents(texts)

import numpy as np
vector_matrix = np.array(vectors).astype('float32')

# Build FAISS Index
dimension = vector_matrix.shape[1]
index = faiss.IndexFlatL2(dimension)
index.add(vector_matrix)

# Save FAISS index
faiss_path = os.path.join(DB_PATH, "index.faiss")
faiss.write_index(index, faiss_path)

# Save JSON metadata (Pickle-Free!)
metadata_path = os.path.join(DB_PATH, "metadata.json")
metadata_store = []
for i, (text, meta) in enumerate(zip(texts, metadatas)):
    metadata_store.append({
        "id": i,
        "text": text,
        "metadata": meta
    })

with open(metadata_path, "w", encoding="utf-8") as f:
    json.dump(metadata_store, f, ensure_ascii=False, indent=2)

# Generate Manifest SHA-256 for integrity check
def compute_sha256(filepath):
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(8192):
            h.update(chunk)
    return h.hexdigest()

manifest = {
    "index.faiss": compute_sha256(faiss_path),
    "metadata.json": compute_sha256(metadata_path),
    "embedding_model": EMBEDDING_MODEL_NAME
}

with open(os.path.join(DB_PATH, "manifest.json"), "w", encoding="utf-8") as f:
    json.dump(manifest, f, indent=2)

print("\n✅ تم بنجاح! تم إنشاء قاعدة البيانات الآمنة بدون Pickle مع SHA-256 Manifest.")
