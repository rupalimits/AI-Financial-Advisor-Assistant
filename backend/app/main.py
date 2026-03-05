"""
FastAPI application entrypoint.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from app.config import settings
from app.core.database import init_db
from app.api.routes import auth, documents, chat, reports, audit


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"Starting RAGFinance API — env={settings.app_env}, llm={settings.llm_provider}")
    await init_db()
    logger.info("Database ready.")
    yield
    logger.info("Shutting down.")


app = FastAPI(
    title="AI Financial Advisor Assistant",
    description="Secure RAG pipeline for financial advisors — powered by GPT-4o + pgvector + LangGraph",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── CORS ───────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ────────────────────────────────────────────────────────────────────
app.include_router(auth.router, prefix="/api")
app.include_router(documents.router, prefix="/api")
app.include_router(chat.router, prefix="/api")
app.include_router(reports.router, prefix="/api")
app.include_router(audit.router, prefix="/api")


@app.get("/health")
async def health():
    return {"status": "ok", "env": settings.app_env, "llm_provider": settings.llm_provider}


