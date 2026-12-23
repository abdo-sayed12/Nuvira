---
title: Nuvira Clinical AI
emoji: 🏥
colorFrom: teal
colorTo: slate
sdk: docker
app_port: 7860
pinned: false
---
# Nuvira Clinical RAG API
Evidence-grounded health assistant: answers health questions in the user's own language, with a verified official Arabic source for the topic.

من تطوير عبدالرحمن السيد · Developed by Abdelrahman El-Sayed

## What it does

- Answers health questions only, in the language and dialect the person writes in.
- Cites official Arabic pages (WHO, ministries of health, MSD Manuals, Mayo Clinic) through a curated catalog of verified deep links, one per specialty and per common condition. The language model never invents a reference.
- Puts red flags first, never diagnoses, never gives dosages.
- Speaks answers aloud with a neural voice chosen from the language and dialect of the reply.

## Layout

- `backend/`: FastAPI app, retrieval, generation prompt, medical-scope gate, Arabic source catalog, speech.
- `frontend/`: React + Vite client.
- `data/`: medical reference library and its vector index.
- `tests/`: retrieval, citation, scope and speech tests.

Provider and model names are deployment configuration and are deliberately kept out of the product interface.
