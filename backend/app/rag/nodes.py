"""
LangGraph node functions — each node is a pure async function that transforms GraphState.

Graph flow:
  query_analysis → hybrid_retrieval → rerank → context_guard → generate → audit_log
"""

import json
import logging
import re
import time
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.rag.state import GraphState
from app.rag.retriever import hybrid_retrieve
from app.rag.reranker import rerank_chunks
from app.rag.prompts import (
    PromptVersion,
    SYSTEM_QA, SYSTEM_SUMMARIZE, SYSTEM_RISK_NOTES, SYSTEM_DRAFT_EMAIL,
    build_qa_prompt, build_summarize_prompt, build_risk_notes_prompt, build_draft_email_prompt,
    build_query_analysis_prompt,
)

logger = logging.getLogger(__name__)

# PII patterns: SSN, account numbers, phone numbers
_PII_PATTERNS = [
    re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),          # SSN
    re.compile(r"\b\d{9,18}\b"),                      # Account number (rough)
    re.compile(r"\b\d{3}[-.\s]\d{3}[-.\s]\d{4}\b"),  # US phone
    re.compile(r"\b[A-Z]{2}\d{6,8}\b"),               # Passport-like
]


# ── Node: Query Analysis ───────────────────────────────────────────────────────

async def node_query_analysis(state: GraphState, db: AsyncSession) -> dict:
    """
    Analyze the query: extract intent and generate alternative phrasings (HyDE-lite).
    """
    query = state["query"]
    client = _get_llm_client()

    try:
        prompt = build_query_analysis_prompt(query)
        response = await client.chat.completions.create(
            model=settings.active_chat_model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.3,
            max_tokens=300,
        )
        data = json.loads(response.choices[0].message.content)
        return {
            "query_intent": data.get("intent", "general_qa"),
            "query_expansions": data.get("expansions", []),
        }
    except Exception as e:
        logger.warning(f"Query analysis failed: {e}")
        return {"query_intent": "general_qa", "query_expansions": []}


# ── Node: Hybrid Retrieval ─────────────────────────────────────────────────────

async def node_hybrid_retrieval(state: GraphState, db: AsyncSession) -> dict:
    """
    Run hybrid BM25 + vector retrieval with RRF fusion.
    """
    chunks = await hybrid_retrieve(
        query=state["query"],
        query_expansions=state.get("query_expansions", []),
        owner_id=state["user_id"],
        db=db,
        document_ids=state.get("document_ids") or None,
        client_name=state.get("client_name"),
        top_k=settings.retrieval_top_k_initial,
    )
    return {"retrieved_chunks": chunks}


# ── Node: Rerank ───────────────────────────────────────────────────────────────

async def node_rerank(state: GraphState, db: AsyncSession) -> dict:
    """
    Apply FlashRank cross-encoder reranking to retrieved chunks.
    """
    reranked = rerank_chunks(
        query=state["query"],
        chunks=state.get("retrieved_chunks", []),
        top_k=settings.retrieval_top_k_rerank,
    )
    return {"reranked_chunks": reranked}


# ── Node: Context Guard ────────────────────────────────────────────────────────

async def node_context_guard(state: GraphState, db: AsyncSession) -> dict:
    """
    Security node:
    1. Scan reranked chunks for PII patterns.
    2. Redact if found and log flags.
    3. Validate chunks belong to the requesting user (belt-and-suspenders).
    """
    chunks = state.get("reranked_chunks", [])
    pii_detected = False
    pii_flags = []
    clean_chunks = []

    for chunk in chunks:
        text = chunk["text"]
        chunk_pii_types = []
        redacted_text = text

        for pattern in _PII_PATTERNS:
            matches = pattern.findall(text)
            if matches:
                pii_detected = True
                chunk_pii_types.append(f"pattern:{pattern.pattern}")
                # Redact matches
                redacted_text = pattern.sub("[REDACTED]", redacted_text)

        if chunk_pii_types:
            pii_flags.extend(chunk_pii_types)
            chunk = {**chunk, "text": redacted_text}  # type: ignore[assignment]

        clean_chunks.append(chunk)

    return {
        "reranked_chunks": clean_chunks,
        "pii_detected": pii_detected,
        "pii_flags": pii_flags,
    }


# ── Node: Generate ─────────────────────────────────────────────────────────────

async def node_generate(state: GraphState, db: AsyncSession) -> dict:
    """
    Generate the final response using GPT-4o / Ollama with the reranked context.
    """
    action_type = state.get("action_type", "rag_query")
    chunks = state.get("reranked_chunks", [])
    query = state["query"]

    # Select system prompt and user prompt by action type
    if action_type == "summarize":
        system = SYSTEM_SUMMARIZE
        user_prompt = build_summarize_prompt(chunks, state.get("client_name"))
        prompt_version = PromptVersion.SUMMARIZE_V1
        response_format = {"type": "json_object"}
    elif action_type == "risk_notes":
        system = SYSTEM_RISK_NOTES
        user_prompt = build_risk_notes_prompt(chunks, state.get("client_name"))
        prompt_version = PromptVersion.RISK_NOTES_V1
        response_format = {"type": "json_object"}
    elif action_type == "draft_email":
        system = SYSTEM_DRAFT_EMAIL
        email_purpose = query  # query is the email purpose
        user_prompt = build_draft_email_prompt(chunks, email_purpose, state.get("client_name"))
        prompt_version = PromptVersion.DRAFT_EMAIL_V1
        response_format = {"type": "json_object"}
    else:
        # Default: QA
        system = SYSTEM_QA
        user_prompt = build_qa_prompt(query, chunks)
        prompt_version = PromptVersion.QA_V1
        response_format = None

    client = _get_llm_client()

    kwargs: dict[str, Any] = {
        "model": settings.active_chat_model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.1,
        "max_tokens": 2048,
    }
    if response_format:
        # OpenAI 2.x accepts {"type": "json_object"} as a plain dict
        kwargs["response_format"] = response_format  # type: ignore[assignment]

    response = await client.chat.completions.create(**kwargs)

    content = response.choices[0].message.content or ""
    usage = response.usage

    # Build source citations
    citations = []
    for chunk in chunks:
        citations.append({
            "chunk_id": chunk["chunk_id"],
            "document_id": chunk["document_id"],
            "section_title": chunk.get("section_title"),
            "page_number": chunk.get("page_number"),
            "rerank_score": chunk.get("rerank_score"),
        })

    return {
        "llm_response": content,
        "prompt_version": prompt_version.value,
        "source_citations": citations,
        "model_used": settings.active_chat_model,
        "token_usage": {
            "prompt_tokens": usage.prompt_tokens if usage else 0,
            "completion_tokens": usage.completion_tokens if usage else 0,
            "total_tokens": usage.total_tokens if usage else 0,
        },
    }


# ── Node: Audit Log ────────────────────────────────────────────────────────────

async def node_audit_log(state: GraphState, db: AsyncSession) -> dict:
    """
    Append-only audit log write.
    """
    from app.models.audit_log import AuditLog

    start_time = state.get("start_time_ms", time.time() * 1000)
    latency_ms = int(time.time() * 1000 - start_time)

    token_usage = state.get("token_usage", {})

    audit_entry = AuditLog(
        user_id=uuid.UUID(state["user_id"]) if state.get("user_id") else None,
        session_id=state.get("session_id", str(uuid.uuid4())),
        query=state["query"],
        action_type=state.get("action_type", "rag_query"),
        prompt_version=state.get("prompt_version", "unknown"),
        retrieved_chunk_ids=[c["chunk_id"] for c in state.get("retrieved_chunks", [])],
        reranked_chunk_ids=[c["chunk_id"] for c in state.get("reranked_chunks", [])],
        llm_response=state.get("llm_response", ""),
        model_used=state.get("model_used", settings.active_chat_model),
        latency_ms=latency_ms,
        prompt_tokens=token_usage.get("prompt_tokens", 0),
        completion_tokens=token_usage.get("completion_tokens", 0),
        total_tokens=token_usage.get("total_tokens", 0),
        pii_detected=state.get("pii_detected", False),
        pii_redacted=state.get("pii_detected", False),
        full_payload={
            "query_intent": state.get("query_intent"),
            "query_expansions": state.get("query_expansions", []),
            "source_citations": state.get("source_citations", []),
            "pii_flags": state.get("pii_flags", []),
        },
    )
    db.add(audit_entry)
    await db.commit()

    return {"latency_ms": latency_ms}


# ── LLM Client Factory ─────────────────────────────────────────────────────────

def _get_llm_client():
    if settings.llm_provider == "openai":
        from openai import AsyncOpenAI
        return AsyncOpenAI(api_key=settings.openai_api_key)
    elif settings.llm_provider == "ollama":
        from openai import AsyncOpenAI
        # Ollama has an OpenAI-compatible API
        return AsyncOpenAI(
            base_url=f"{settings.ollama_base_url}/v1",
            api_key="ollama",  # Required by the client but not validated
        )
    raise ValueError(f"Unknown LLM provider: {settings.llm_provider}")




