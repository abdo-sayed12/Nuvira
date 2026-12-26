# Medical data used by Nuvira — sources and licences

Every file here is cleared for commercial use, including a product with paid plans.
Keep this file in the repository and update it whenever a corpus is added or removed.

| File | Raw Rows | Cleaned Rows | Indexed Rows | What it is | Licence | Commercial use | Required attribution |
|---|---|---|---|---|---|---|---|
| shifaa-medical-qa.jsonl | 12,506 | 10,800 | 10,622 (200 holdout excluded) | Arabic medical questions with doctor answers, by category and subcategory. Doctor names, consultation ids, opening basmalas/greetings, organisation names, and closing prayers removed. | Apache 2.0 | Yes | Keep the licence text, name the source, state that fields were removed |
| arabic-medical-questions.jsonl | 47,705 | 45,290 | 0 (answerless; cleaned & verified only) | Real Arabic medical questions with a category label. No answers. Cleaned and recounted; excluded from RAG answer context to protect retrieval precision. | Apache 2.0 | Yes | Keep the licence text, name the source |
| clinical-en-ar-pairs.jsonl | 48,297 | 36,618 | 36,618 | English clinical sentence and its Arabic translation, sentence-aligned. License headers (`CC BY 4.0`), URLs, and non-sentence labels removed. | MIT | Yes | Keep the copyright notice |
| arabic-dialect-to-msa.jsonl | 459 | 459 | 459 (runtime dialect mapper) | Colloquial Arabic medical phrase mapped to standard Arabic, with a department. Applied before retrieval so queries search with both dialect and MSA forms. | CC BY 4.0 | Yes | Credit the dataset and its author |

## Sources

- Shifaa Arabic Medical Consultations: https://huggingface.co/datasets/Ahmed-Selem/Shifaa_Arabic_Medical_Consultations
- Medical Consultation Questions in Arabic: https://huggingface.co/datasets/Youssefx64/Medical-Consultation-Questions-in-Arabic
- medical-english-arabic-clinical-corpus: https://huggingface.co/datasets/SOULx1s/medical-english-arabic-clinical-corpus
- rafeeq arabic medical dialect: https://huggingface.co/datasets/Mayssm/rafeeq-arabic-medical-dialect

## Deliberately not used

- CC BY-NC datasets (for example M2LAMQA, derived from altibbi): non-commercial only, unusable once the product takes money.
- Datasets with no licence stated: all rights reserved by default.

## Rules for how this data may be used inside the product

1. These files support retrieval. They are not citable sources.
2. Only the seven approved publishers are ever cited to the user.
3. A consultation answer is never shown as authoritative medical advice.
4. No personal data: doctor names, consultation numbers and any identifiers are stripped before ingestion.

## Retrieval and host architecture

- **Publisher index (`data/processed/my_rag`)**: Contains **2,617 English-only chunks** from 7 WHO and American Heart Association (Circulation) PDFs. Kept **byte-identical**.
- **Production host runtime (`pyproject.toml`)**: Does not install `torch`, `transformers`, or local HuggingFace models. Production reaches a Cloudflare Worker (`CF_AI_WORKER_URL`) for `/embed` (FAISS vector retrieval) and `/rerank`, with lexical `BM25` (`rank-bm25`) as fallback.
- **Medical corpus index (`data/processed/medical_corpus/corpus.sqlite`)**: Separate SQLite FTS5 lexical index (**47,240 cleaned documents**: 10,622 Shifaa Q&A + 36,618 clinical EN-AR sentence pairs) built by `scripts/ingest_medical_corpora.py`. It is the **first Arabic content** in Nuvira's index, queried alongside `my_rag` via `retrieve_with_corpora()` so publisher chunks retain priority and consultation rows can add context without ever crowding out approved publishers or entering `sources`.
