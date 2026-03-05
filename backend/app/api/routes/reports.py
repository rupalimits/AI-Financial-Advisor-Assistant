"""
Report generation routes:
POST /reports/summarize     → portfolio summary JSON
POST /reports/risk-notes    → risk assessment JSON
POST /reports/draft-email   → client email JSON
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.rag.graph import run_rag_pipeline

router = APIRouter(prefix="/reports", tags=["reports"])


class ReportRequest(BaseModel):
    document_ids: list[str]
    client_name: str | None = None
    session_id: str | None = None


class EmailReportRequest(ReportRequest):
    email_purpose: str


class ReportResponse(BaseModel):
    session_id: str
    data: dict           # Parsed JSON from LLM
    raw_response: str    # Original LLM string
    source_citations: list[dict]
    latency_ms: int
    token_usage: dict


@router.post("/summarize", response_model=ReportResponse)
async def summarize(
    body: ReportRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Generate a structured portfolio summary."""
    return await _run_report(
        query="Generate a comprehensive portfolio summary",
        action_type="summarize",
        body=body,
        current_user=current_user,
        db=db,
    )


@router.post("/risk-notes", response_model=ReportResponse)
async def risk_notes(
    body: ReportRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Generate structured risk assessment notes."""
    return await _run_report(
        query="Analyze and identify all financial risks",
        action_type="risk_notes",
        body=body,
        current_user=current_user,
        db=db,
    )


@router.post("/draft-email", response_model=ReportResponse)
async def draft_email(
    body: EmailReportRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Draft a professional client email."""
    return await _run_report(
        query=body.email_purpose,
        action_type="draft_email",
        body=body,
        current_user=current_user,
        db=db,
    )


async def _run_report(
    query: str,
    action_type: str,
    body: ReportRequest,
    current_user: User,
    db: AsyncSession,
) -> ReportResponse:
    import json

    session_id = body.session_id or str(uuid.uuid4())

    final_state = await run_rag_pipeline(
        query=query,
        user_id=str(current_user.id),
        session_id=session_id,
        db=db,
        action_type=action_type,
        document_ids=body.document_ids,
        client_name=body.client_name,
    )

    raw = final_state.get("llm_response", "{}")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        data = {"raw": raw}

    return ReportResponse(
        session_id=session_id,
        data=data,
        raw_response=raw,
        source_citations=final_state.get("source_citations", []),
        latency_ms=final_state.get("latency_ms", 0),
        token_usage=final_state.get("token_usage", {}),
    )

