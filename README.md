# 🤖 AI Financial Advisor Assistant

> **A production-grade, secure RAG (Retrieval-Augmented Generation) system for financial advisors — powered by GPT-4o · pgvector · LangGraph · FastAPI · React**

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![LangGraph](https://img.shields.io/badge/LangGraph-0.2-FF6B35)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16+pgvector-336791?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

---

## 📌 What Is This?

Financial advisors deal with thousands of pages of client documents, SEC filings, portfolio reports, and market data. This assistant lets them:

- 💬 **Chat with their documents** — ask natural language questions about any uploaded file
- 📊 **Summarize client portfolios** — instant structured summaries from uploaded `.txt` / `.pdf` / `.docx`
- 📝 **Draft compliance reports** — GPT-4o writes audit-ready reports from retrieved context
- 🔒 **Stay compliant** — PII auto-redaction, append-only audit logs, row-level access control
- 🔄 **Work offline** — switch to Llama 3.2 via Ollama with one env variable change

---

## 🏗️ Architecture Overview

Think of this system as a **smart research assistant** sitting between the advisor and their documents:

1. **You ask a question** in the chat UI (built with React)
2. **The question travels** to a FastAPI backend — you're authenticated via a JWT token so only your documents are accessible
3. **LangGraph takes over** — it's like a pipeline manager that runs your question through a series of smart steps in order
4. **The answer streams back** to your browser word-by-word (just like ChatGPT) via Server-Sent Events

Here's the full picture:

```
  ┌─────────────────────────────────────────────────────────────────────┐
  │  YOUR BROWSER                                                       │
  │  React UI  →  you type a question, see the answer stream in        │
  └──────────────────────────┬──────────────────────────────────────────┘
                             │  HTTPS request (JWT token attached)
                             ▼
  ┌─────────────────────────────────────────────────────────────────────┐
  │  FASTAPI BACKEND                                                    │
  │  Authenticates you, then hands your question to LangGraph          │
  └──────────────────────────┬──────────────────────────────────────────┘
                             │
                             ▼
  ┌─────────────────────────────────────────────────────────────────────┐
  │  LANGGRAPH PIPELINE  (runs these 6 steps in sequence)              │
  │                                                                     │
  │  Step 1 — Understand the question                                  │
  │           GPT-4o reads your query and figures out what you really  │
  │           want, then creates 3 alternative ways to phrase it       │
  │           (so we find more relevant documents)                     │
  │                                                                     │
  │  Step 2 — Find the most relevant document chunks                   │
  │           Two searches run in parallel then get merged:            │
  │           • Vector search — finds chunks that MEAN the same thing  │
  │           • Keyword search (BM25) — finds chunks with exact words  │
  │           Both results are combined using RRF ranking              │
  │                                                                     │
  │  Step 3 — Pick the best 5 chunks                                   │
  │           A fast local AI model (FlashRank) re-scores the top     │
  │           results and keeps only the 5 most relevant ones         │
  │                                                                     │
  │  Step 4 — Protect sensitive data                                   │
  │           Before any text reaches the LLM, a PII scanner strips   │
  │           out SSNs, account numbers, and phone numbers            │
  │                                                                     │
  │  Step 5 — Generate the answer                                      │
  │           GPT-4o reads the 5 safe chunks and writes a grounded    │
  │           response — it can only say what the documents support   │
  │                                                                     │
  │  Step 6 — Write to the audit log                                   │
  │           The question, chunks used, response, token count, and   │
  │           any PII flags are permanently recorded (no edits/deletes)│
  └──────────────────────────┬──────────────────────────────────────────┘
                             │  streams back word-by-word
                             ▼
                      Your browser — answer appears live
```

**The database (PostgreSQL + pgvector) sits underneath everything** — it stores your documents, the vector embeddings for search, and the audit trail.

---

## 💻 Tech Stack

| Layer | Technology |
|---|---|
| **LLM** | GPT-4o (OpenAI) · Llama 3.2 via Ollama (offline fallback) |
| **Embeddings** | `text-embedding-3-large` (3072-dim) · `nomic-embed-text` (Ollama) |
| **Vector DB** | PostgreSQL 16 + pgvector 0.8 (HNSW index) |
| **BM25** | `rank-bm25` + Reciprocal Rank Fusion |
| **Reranker** | FlashRank `ms-marco-MiniLM-L-12-v2` (local, CPU) |
| **Orchestration** | LangGraph 0.2 (StateGraph, async streaming) |
| **Backend** | FastAPI 0.115 + asyncpg + SQLAlchemy 2.0 (async) |
| **Auth** | JWT HS256 · role-based (advisor / admin) |
| **Document Parsing** | Docling 2.x + pdfplumber fallback + python-docx |
| **Frontend** | React 18 + Vite 5 + TailwindCSS + Zustand |
| **Evaluation** | deepeval 1.x (Faithfulness, Answer Relevancy, Context Precision) |
| **Containers** | Docker Compose (postgres + backend + frontend) |

---

## 📂 Project Structure

```
AI-Financial-Advisor-Assistant/
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── pyproject.toml
│   └── app/
│       ├── main.py               # FastAPI entrypoint + lifespan
│       ├── config.py             # pydantic-settings (all env vars)
│       ├── api/
│       │   ├── deps.py           # JWT dependency injection
│       │   └── routes/
│       │       ├── auth.py       # POST /auth/register, /login, /me
│       │       ├── documents.py  # POST /documents/upload, GET /documents
│       │       ├── chat.py       # POST /chat  &  POST /chat/stream (SSE)
│       │       ├── reports.py    # POST /reports/generate
│       │       └── audit.py      # GET /audit/logs
│       ├── core/
│       │   ├── database.py       # Async SQLAlchemy engine + init_db()
│       │   └── security.py       # JWT create/decode, bcrypt helpers
│       ├── ingestion/
│       │   ├── parser.py         # Docling + pdfplumber fallback
│       │   ├── chunker.py        # Token-aware sliding window chunker
│       │   ├── embedder.py       # OpenAI / Ollama embedding wrapper
│       │   └── pipeline.py       # Orchestrates parse → chunk → embed → store
│       ├── rag/
│       │   ├── state.py          # GraphState TypedDict
│       │   ├── nodes.py          # All 6 LangGraph node functions
│       │   ├── graph.py          # StateGraph wiring + run_rag_pipeline()
│       │   ├── retriever.py      # pgvector cosine + BM25 + RRF
│       │   ├── reranker.py       # FlashRank wrapper
│       │   └── prompts.py        # Versioned system prompts
│       └── models/
│           ├── user.py           # User ORM (advisor / admin roles)
│           ├── document.py       # Document ORM
│           ├── chunk.py          # Chunk ORM + pgvector column
│           └── audit_log.py      # AuditLog ORM (append-only)
├── frontend/
│   ├── Dockerfile
│   ├── vite.config.ts
│   ├── tailwind.config.ts
│   └── src/
│       ├── App.tsx               # Layout + routing
│       ├── api/client.ts         # Typed fetch wrappers
│       ├── store/chatStore.ts    # Zustand global state
│       └── components/
│           ├── ChatInterface.tsx  # SSE streaming chat UI
│           ├── DocumentUpload.tsx # Drag-and-drop document upload
│           ├── ReportPanel.tsx    # Report generation UI
│           └── AuditLog.tsx       # Read-only audit trail viewer
├── scripts/
│   ├── generate_synthetic_data.py  # Generates 15 fake client portfolios
│   ├── download_sec_filings.py     # Downloads 10-K/10-Q from SEC EDGAR
│   └── seed_db.py                  # Seeds users + ingests demo documents
├── tests/
│   ├── unit/
│   │   ├── test_chunker.py          # Chunking logic tests (no DB needed)
│   │   └── test_reranker.py         # Reranker scoring tests (no DB needed)
│   └── eval/
│       └── test_financebench_eval.py  # deepeval RAG benchmark evaluation
├── data/
│   ├── raw/                        # Downloaded SEC PDFs (gitignored)
│   └── synthetic/                  # Generated portfolios (gitignored)
├── docker-compose.yml
├── .env.example                    # All env vars with descriptions
└── conftest.py
```

---

## 🚀 Quick Start

### Prerequisites

- **Docker Desktop** installed and running
- **OpenAI API key** — or Ollama for fully offline mode
- Python 3.12+ (only needed for the data-generation scripts)

---

### ▶ Option A — Docker Compose (Recommended, Full Stack)

**Step 1 — Clone and configure**
```bash
git clone https://github.com/rupalimits/AI-Financial-Advisor-Assistant.git
cd AI-Financial-Advisor-Assistant

cp .env.example .env
# Open .env and paste your OPENAI_API_KEY
```

**Step 2 — Generate sample data**
```bash
pip install faker
python scripts/generate_synthetic_data.py
# Creates 15 synthetic client portfolio .txt files in data/synthetic/
```

**Step 3 — Start all services**
```bash
docker compose up -d
# Launches: postgres (pgvector) · backend (FastAPI) · frontend (React/Vite)
# First run pulls images and builds — takes ~2 min
```

**Step 4 — Seed the database**
```bash
docker compose exec backend python /app/../scripts/seed_db.py
# Creates demo users + ingests all synthetic portfolio documents
```

**Step 5 — Open the app**

| Service | URL |
|---|---|
| **React Frontend** | http://localhost:5173 |
| **API Swagger UI** | http://localhost:8000/docs |
| **API ReDoc** | http://localhost:8000/redoc |
| **Health Check** | http://localhost:8000/health |

**Demo credentials**
```
Email:    advisor@ragfinance.com
Password: Advisor123!
```

---

### ▶ Option B — Local Development (No Docker for app, DB in Docker)

```bash
# 1. Start only the database
docker compose up postgres -d

# 2. Backend
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# 3. Frontend (new terminal)
cd frontend
npm install
npm run dev
```

---

## ⚙️ Environment Variables Reference

Copy `.env.example` to `.env` and fill in the values below:

| Variable | Default | Description |
|---|---|---|
| `LLM_PROVIDER` | `openai` | `openai` or `ollama` |
| `OPENAI_API_KEY` | *(required)* | Your OpenAI API key |
| `OPENAI_CHAT_MODEL` | `gpt-4o` | Chat completion model |
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-large` | Embedding model name |
| `OPENAI_EMBEDDING_DIMENSIONS` | `3072` | Vector dimensions (must match DB index) |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server URL |
| `OLLAMA_CHAT_MODEL` | `llama3.2:3b` | Ollama chat model |
| `OLLAMA_EMBEDDING_MODEL` | `nomic-embed-text` | Ollama embedding model |
| `DATABASE_URL` | `postgresql+asyncpg://...` | Full async DB connection string |
| `SECRET_KEY` | *(change this!)* | JWT signing secret — use a 64-char random string in production |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | JWT time-to-live |
| `RETRIEVAL_TOP_K_INITIAL` | `20` | Vector candidates fetched before reranking |
| `RETRIEVAL_TOP_K_RERANK` | `5` | Final chunks sent to the LLM |
| `CHUNK_SIZE_TOKENS` | `512` | Tokens per document chunk |
| `CHUNK_OVERLAP_TOKENS` | `50` | Token overlap between consecutive chunks |
| `RRF_K` | `60` | Reciprocal Rank Fusion constant |
| `MAX_UPLOAD_SIZE_MB` | `50` | Max file size for document upload |

---

## 🌐 API Reference

| Method | Route | Auth Required | Description |
|---|---|---|---|
| `POST` | `/api/auth/register` | ❌ | Register a new advisor account |
| `POST` | `/api/auth/login` | ❌ | Login with email/password → JWT token |
| `GET` | `/api/auth/me` | ✅ | Get current authenticated user |
| `POST` | `/api/documents/upload` | ✅ | Upload PDF / DOCX / TXT for ingestion |
| `GET` | `/api/documents` | ✅ | List documents (scoped to your account) |
| `POST` | `/api/chat/` | ✅ | Single-turn RAG query → JSON response |
| `POST` | `/api/chat/stream` | ✅ | Streaming RAG query → Server-Sent Events |
| `POST` | `/api/reports/generate` | ✅ | Generate a structured compliance report |
| `GET` | `/api/audit/logs` | ✅ admin | View the full append-only audit trail |
| `GET` | `/health` | ❌ | Health check + current LLM provider |

Full interactive docs available at **http://localhost:8000/docs** when the backend is running.

---

## 🔐 Security Design

| Feature | Implementation |
|---|---|
| **Row-level data isolation** | Every vector search filters by `owner_id` — advisors never see each other's documents |
| **PII auto-redaction** | Regex patterns for SSN, account numbers, phone numbers — strips PII before the LLM sees any context |
| **Append-only audit log** | No `UPDATE` / `DELETE` permissions on `audit_logs` — every query is permanently recorded |
| **Short-lived JWTs** | HS256 signed, 60-minute expiry, role (`advisor`/`admin`) embedded in payload |
| **Prompt versioning** | Every LLM call records the exact prompt version string for compliance replay |
| **bcrypt password hashing** | `passlib[bcrypt]` — plaintext passwords are never stored |

---

## 🔧 Switching to Fully Offline Mode (Ollama)

```bash
# 1. Pull both models locally
ollama pull llama3.2:3b
ollama pull nomic-embed-text

# 2. Set the provider in .env
LLM_PROVIDER=ollama

# 3. Restart the backend
docker compose restart backend
```

Zero code changes needed — `config.py` auto-routes `active_chat_model` and `active_embedding_model` based on the `LLM_PROVIDER` variable.

---

## 🧪 Running Tests

```bash
# Install dependencies
pip install -r backend/requirements.txt

# Unit tests — no DB or API key required (~3 seconds)
pytest tests/unit/ -v

# RAG quality evaluation — requires OPENAI_API_KEY + running DB
pytest tests/eval/ -v

# With coverage report
pytest --cov=backend/app tests/unit/ -v
```

---

## 📊 Datasets

| Dataset | Source | Usage |
|---|---|---|
| **Synthetic Portfolios** | `scripts/generate_synthetic_data.py` (Faker) | 15 demo client `.txt` portfolio files |
| **SEC EDGAR 10-K / 10-Q** | `sec-edgar-downloader` — `scripts/download_sec_filings.py` | Real annual & quarterly filings for RAG |
| **FinanceBench** | `PatronusAI/financebench` on HuggingFace | Benchmark Q&A pairs for RAG evaluation |
| **FOMC Minutes** | federalreserve.gov | Macroeconomic context documents |

---

## 🤝 Contributing

1. Fork this repository
2. Create your feature branch: `git checkout -b feature/my-feature`
3. Commit your changes: `git commit -m "feat: describe what you added"`
4. Push to your branch: `git push origin feature/my-feature`
5. Open a Pull Request against `main`

---

## 📄 License

This project is licensed under the **MIT License**.

---

<div align="center">
  Built with ❤️ using GPT-4o · LangGraph · FastAPI · pgvector · React
</div>



