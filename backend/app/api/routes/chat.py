"""
Chat routes — RAG query with SSE streaming.
POST /chat        → standard JSON response
POST /chat/stream → Server-Sent Events streaming
"""

import uuid
import json
import time
import asyncio
from typing import Annotated, AsyncIterator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.rag.graph import run_rag_pipeline, build_rag_graph
from app.rag.state import GraphState

router = APIRouter(prefix="/chat", tags=["chat"])


class ChatRequest(BaseModel):
    query: str
    session_id: str | None = None
    document_ids: list[str] = []
    client_name: str | None = None


class SourceCitation(BaseModel):
    chunk_id: str
    document_id: str
    section_title: str | None
    page_number: int | None
    rerank_score: float | None


class ChatResponse(BaseModel):
    response: str
    session_id: str
    query_intent: str | None
    source_citations: list[SourceCitation]
    pii_detected: bool
    latency_ms: int
    token_usage: dict
    model_used: str


@router.post("/", response_model=ChatResponse)
async def chat(
    body: ChatRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    session_id = body.session_id or str(uuid.uuid4())

    final_state = await run_rag_pipeline(
        query=body.query,
        user_id=str(current_user.id),
        session_id=session_id,
        db=db,
        action_type="rag_query",
        document_ids=body.document_ids or None,
        client_name=body.client_name,
    )

    return ChatResponse(
        response=final_state.get("llm_response", ""),
        session_id=session_id,
        query_intent=final_state.get("query_intent"),
        source_citations=[SourceCitation(**c) for c in final_state.get("source_citations", [])],
        pii_detected=final_state.get("pii_detected", False),
        latency_ms=final_state.get("latency_ms", 0),
        token_usage=final_state.get("token_usage", {}),
        model_used=final_state.get("model_used", ""),
    )


@router.post("/stream")
async def chat_stream(
    body: ChatRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """
    SSE streaming endpoint.
    Uses LangGraph .astream() to emit intermediate node outputs as SSE events,
    then sends the final response.
    """
    import time as _time
    session_id = body.session_id or str(uuid.uuid4())

    async def event_generator() -> AsyncIterator[str]:
        try:
            graph = build_rag_graph(db)

            initial_state: GraphState = {
                "query": body.query,
                "session_id": session_id,
                "user_id": str(current_user.id),
                "action_type": "rag_query",
                "document_ids": body.document_ids or [],
                "client_name": body.client_name,
                "query_intent": None,
                "query_expansions": [],
                "retrieved_chunks": [],
                "reranked_chunks": [],
                "pii_detected": False,
                "pii_flags": [],
                "prompt_version": "",
                "llm_response": "",
                "source_citations": [],
                "start_time_ms": _time.time() * 1000,
                "latency_ms": 0,
                "token_usage": {},
                "model_used": "",
                "error": None,
            }

            # astream yields state updates after each node completes
            final_state: dict = {}
            async for state_update in graph.astream(initial_state):
                # Each update is {node_name: partial_state_dict}
                for node_name, node_output in state_update.items():
                    if node_name == "rerank" and "reranked_chunks" in node_output:
                        citations = node_output["reranked_chunks"][:5]
                        yield f"data: {json.dumps({'type': 'sources', 'node': node_name, 'citations': citations})}\n\n"
                    elif node_name == "generate" and "llm_response" in node_output:
                        yield f"data: {json.dumps({'type': 'response', 'content': node_output['llm_response']})}\n\n"
                    final_state.update(node_output)

            yield f"data: {json.dumps({'type': 'done', 'session_id': session_id})}\n\n"

        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )



