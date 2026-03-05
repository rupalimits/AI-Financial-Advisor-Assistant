"""
LangGraph state definition for the RAG agent.
Every node reads from and writes to GraphState.
LangGraph 1.x: list fields that are REPLACED (not appended) use plain type annotations.
Fields written by only ONE node are fine as-is. We use operator.setitem semantics.
"""

import uuid
from typing import TypedDict, Any


class RetrievedChunk(TypedDict):
    chunk_id: str
    document_id: str
    text: str
    section_title: str | None
    page_number: int | None
    is_table: bool
    vector_score: float
    bm25_score: float
    rrf_score: float
    rerank_score: float | None


class GraphState(TypedDict):
    # ── Input ─────────────────────────────────────────────────────────────────
    query: str
    session_id: str
    user_id: str | None
    action_type: str          # "rag_query" | "summarize" | "risk_notes" | "draft_email"
    document_ids: list[str]   # Optional filter — empty means search all user docs
    client_name: str | None   # Optional client filter

    # ── Query Analysis ────────────────────────────────────────────────────────
    query_intent: str | None
    query_expansions: list[str]  # Alternative phrasings for HyDE-lite

    # ── Retrieval ─────────────────────────────────────────────────────────────
    retrieved_chunks: list[RetrievedChunk]
    reranked_chunks: list[RetrievedChunk]

    # ── Security ──────────────────────────────────────────────────────────────
    pii_detected: bool
    pii_flags: list[str]

    # ── Generation ───────────────────────────────────────────────────────────
    prompt_version: str
    llm_response: str
    source_citations: list[dict]

    # ── Metrics ───────────────────────────────────────────────────────────────
    start_time_ms: float
    latency_ms: int
    token_usage: dict[str, int]
    model_used: str

    # ── Error handling ────────────────────────────────────────────────────────
    error: str | None

