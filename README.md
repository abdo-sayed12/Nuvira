---
<<<<<<< HEAD

**Nuvira** (formerly Nuvira) is an elite, fully-integrated, and highly secure AI medical ecosystem. Acting as a "World-Class Medical Consultant," Nuvira is built on robust healthcare protocols (like WHO guidelines). It analyzes medical imaging, provides pinpoint accurate home-care guidance, and diagnoses complex cases—all while maintaining the warm, deeply empathetic, and natural tone of a senior human physician.

## 🏗️ Architecture & Tech Stack

- **Authentication & Security:** Supabase (JWT validation, RLS, IDOR-protected endpoints).
- **Vector Database (RAG):** FAISS (CPU) - Ultra-fast vector retrieval.
- **Embeddings Model:** `sentence-transformers/all-MiniLM-L6-v2` through fastembed and onnxruntime: a small ONNX model, no GPU, no API key, no external service.
- **Reranker Model:** BAAI/bge-reranker-base - Guaranteeing the highest precision in medical context retrieval.
- **LLM & Vision Engine:** Powered by **Groq API** (`openai/gpt-oss-120b` or Qwen 3.6 Vision equivalents) for lightning-fast multimodal reasoning and natural language generation.
- **Backend Framework:** FastAPI (Python) - Asynchronous, rate-limited, and highly scalable.
- **Frontend Framework:** React.js (Vite, TypeScript, Tailwind CSS) - Glassmorphism UI with smooth animations.

## 📂 Project Structure

- `data/`: Contains raw PDFs and processed vector indices (FAISS & chunk data).
- `backend/`: FastAPI server, Supabase Auth middleware, RAG retrieval logic, and the intelligent LLM generator pipeline.
- `frontend/`: The interactive, multi-lingual React application.
- `tests/`: Comprehensive security test suites (IDOR, Auth Boundary).

## 🚀 Running it locally from a clean clone

Prerequisites: Python 3.10 (the version this project is verified on), Node 20+, and a Supabase project.

```bash
# 1. Code and dependencies
git clone https://github.com/abdo-sayed12/Nuvira.git
cd Nuvira
python3.10 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 2. Database (once per Supabase project)
#    Open https://app.supabase.com -> SQL Editor and run, in this order:
#      supabase/migrations/0001_initial_schema.sql
#      supabase/migrations/0002_row_level_security.sql

# 3. Configuration
cp .env.example .env               # then fill in the values
#    SUPABASE_URL, SUPABASE_ANON_KEY, SUPABASE_SERVICE_ROLE_KEY,
#    SUPABASE_JWT_SECRET, GROQ_API_KEY

# 4. Backend
uvicorn backend.api:app --port 8000

# 5. Is it alive?
curl http://127.0.0.1:8000/health/live     # {"status":"ok"}
curl http://127.0.0.1:8000/health/ready    # {"status":"ready"}

# 6. Frontend
cd frontend && npm install && npm run dev
```

**On a server, set `ENVIRONMENT=production` in `.env`. On your own machine, set `ENVIRONMENT=development`. The backend now refuses to start if `ENVIRONMENT` is missing, so it can never quietly run a real deployment as a laptop test.**

Notes:

- `backend/config.py` is committed and contains no secrets. Every setting is read from the environment, so `.env` is the only file that holds keys.
- The first backend start downloads one small ONNX embedding model (about 90 MB) and loads the index. The whole service measures around 250 MB resident, which is what lets it run on a free 512 MB host.
- The schema lives in `supabase/migrations/`; see `supabase/README.md` for how to apply it and what the policies do.

## ✨ Key Features

### 🧠 1. The "Genius" AI Engine (Clinical Persona)
- **Chameleon Linguistic Mirroring:** The AI dynamically detects the user's dialect (e.g., Egyptian Colloquial vs. Modern Standard Arabic) and mirrors it flawlessly, removing all robotic stiffness and speaking like a highly empathetic, senior consultant doctor.
- **Global Medical Sourcing:** Instead of quoting raw filenames, Nuvira elegantly attributes clinical evidence to world-renowned institutions (WHO, AHA, ADA) in a structured, professional `### 📚 المراجع الطبية الداعمة` section.
- **Multimodal Medical Vision:** Seamlessly upload X-rays, lab results, or skin condition images for instant, deep programmatic analysis.

### 💻 2. Immersive Frontend UI/UX
- **Instant Progressive TTS:** Click the speaker icon to hear the doctor's response spoken aloud. Nuvira uses streaming chunking to start audio playback instantly.
- **11 Global Languages:** Instant dynamic translation of the entire UI with automatic RTL/LTR direction switching and user preference persistence.
- **Geo-IP Emergency System:** Detects the patient's country and automatically displays the correct local emergency hotline (e.g., 997 for Saudi Arabia, 123 for Egypt).
- **Inline Message Editing:** Users can edit their previous messages inline (like ChatGPT), instantly truncating the conversation history and generating a new accurate response.

### 🛡️ 3. Enterprise-Grade Security
- **Supabase Authentication:** Complete JWT validation middleware strictly verifying every API request.
- **IDOR & Boundary Protection:** Users can only access their own sessions and data. Robust defensive programming ensures complete isolation.
- **Strict Gitignore:** Total protection of `.env`, `backend/config.py`, `.hf_cache`, and `node_modules` to prevent secret leaks and repository bloat.

### 💼 4. Business Model & Monetization
Nuvira is not just a chatbot; it's a **Ready-to-Launch Startup**:
- **Medical Marketplace:** A dedicated services screen allowing patients to browse top labs, scan centers, and clinics, and book them directly.
- **Concierge MVP Model:** Minimal operational cost startup model where booking requests are routed via WhatsApp for human confirmation and payment.
- **Dynamic Markup Commission:** An intelligent algorithm automatically reads the base medical service price, adds the platform's commission (`APP_COMMISSION`), and displays the final transparent price to the patient.
- **Investor Pitch Simulation:** A specialized interactive window built for investors and judges. Clicking "Book" triggers a breakdown of the "Capital Cycle" and profit distribution (Platform % vs. Provider %), proving the immediate readiness of the commercial model.

--------------

<img width="958" height="475" alt="image" src="https://github.com/user-attachments/assets/71bc3cf8-ed21-4f9e-a693-b1c4bad6dda8" />  <img width="959" height="475" alt="image" src="https://github.com/user-attachments/assets/ac8cdffc-9e28-41f7-8ea2-da0bc52fcf54" />  <img width="959" height="472" alt="image" src="https://github.com/user-attachments/assets/5a9a2721-f2de-4463-a1e8-faf9b6c7dd1e" />  <img width="959" height="475" alt="image" src="https://github.com/user-attachments/assets/907119a6-60ee-4c11-8f8b-56817979fdaa" />   <img width="959" height="476" alt="image" src="https://github.com/user-attachments/assets/db20c576-1fed-4d70-a88d-0cb3085500c1" />






## 🚀 Getting Started

### 1. Environment Variables
Create a `.env` file in the root directory (never committed) with your keys:
```env
GROQ_API_KEY=gsk_...
SUPABASE_URL=https://...
SUPABASE_ANON_KEY=...
SUPABASE_JWT_SECRET=...
```

### 2. Backend Setup
```bash
# Install Python dependencies
pip install -r requirements.txt

# Run the FastAPI server
uvicorn backend.api:app --host 0.0.0.0 --port 8000 --reload
```

### 3. Frontend Setup
```bash
cd frontend

# Install Node modules (first time only)
npm install

# Run the Vite development server
npm run dev
```

=======
title: Nuvira Clinical AI
emoji: 🏥
colorFrom: teal
colorTo: slate
sdk: docker
app_port: 7860
pinned: false
>>>>>>> origin/prod/v1-release
---
# Nuvira Clinical RAG API
Evidence-grounded health assistant: answers health questions in the user's own language, with a verified official Arabic source for the topic.

من تطوير عبدالرحمن السيد · Developed by Abdelrahman El-Sayed

## What it does

<<<<<<< HEAD
Nuvira is a solo-developed ecosystem, architected from the ground up to revolutionize digital healthcare through cutting-edge Generative AI, robust security, and deeply empathetic user experiences.
=======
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
>>>>>>> origin/prod/v1-release
