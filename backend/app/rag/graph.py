"""
LangGraph StateGraph definition — wires all nodes into the RAG pipeline.

Flow:
  START → query_analysis → hybrid_retrieval → rerank → context_guard → generate → audit_log → END
"""

import time
import logging

from langgraph.graph import StateGraph, END, START

from app.rag.state import GraphState
from app.rag.nodes import (
    node_query_analysis,
    node_hybrid_retrieval,
    node_rerank,
    node_context_guard,
    node_generate,
    node_audit_log,
)

logger = logging.getLogger(__name__)


def build_rag_graph(db):
    """
    Build and compile the LangGraph RAG pipeline.
    db: AsyncSession — injected into each node via closure.
    """

    async def _query_analysis(state: GraphState) -> dict:
        return await node_query_analysis(state, db)

    async def _hybrid_retrieval(state: GraphState) -> dict:
        return await node_hybrid_retrieval(state, db)

    async def _rerank(state: GraphState) -> dict:
        return await node_rerank(state, db)

    async def _context_guard(state: GraphState) -> dict:
        return await node_context_guard(state, db)

    async def _generate(state: GraphState) -> dict:
        return await node_generate(state, db)

    async def _audit_log(state: GraphState) -> dict:
        return await node_audit_log(state, db)

    # ── Build graph ────────────────────────────────────────────────────────────
    graph = StateGraph(GraphState)

    graph.add_node("query_analysis", _query_analysis)
    graph.add_node("hybrid_retrieval", _hybrid_retrieval)
    graph.add_node("rerank", _rerank)
    graph.add_node("context_guard", _context_guard)
    graph.add_node("generate", _generate)
    graph.add_node("audit_log", _audit_log)

    # ── Edges ──────────────────────────────────────────────────────────────────
    graph.add_edge(START, "query_analysis")
    graph.add_edge("query_analysis", "hybrid_retrieval")
    graph.add_edge("hybrid_retrieval", "rerank")
    graph.add_edge("rerank", "context_guard")
    graph.add_edge("context_guard", "generate")
    graph.add_edge("generate", "audit_log")
    graph.add_edge("audit_log", END)

    return graph.compile()


async def run_rag_pipeline(
    query: str,
    user_id: str,
    session_id: str,
    db,
    action_type: str = "rag_query",
    document_ids: list[str] | None = None,
    client_name: str | None = None,
) -> GraphState:
    """
    Convenience runner — builds graph, sets initial state, runs pipeline.
    Returns the final GraphState.
    """
    graph = build_rag_graph(db)

    initial_state: GraphState = {
        "query": query,
        "session_id": session_id,
        "user_id": user_id,
        "action_type": action_type,
        "document_ids": document_ids or [],
        "client_name": client_name,
        "query_intent": None,
        "query_expansions": [],
        "retrieved_chunks": [],
        "reranked_chunks": [],
        "pii_detected": False,
        "pii_flags": [],
        "prompt_version": "",
        "llm_response": "",
        "source_citations": [],
        "start_time_ms": time.time() * 1000,
        "latency_ms": 0,
        "token_usage": {},
        "model_used": "",
        "error": None,
    }

    final_state = await graph.ainvoke(initial_state)  # type: ignore[arg-type]
    return final_state



