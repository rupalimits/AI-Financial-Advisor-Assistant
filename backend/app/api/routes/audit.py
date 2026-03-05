"""
Audit log routes — paginated query of all RAG interactions.
Accessible by the owning advisor (own logs) or admin (all logs).
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User, UserRole
from app.models.audit_log import AuditLog

router = APIRouter(prefix="/audit", tags=["audit"])


class AuditLogResponse(BaseModel):
    id: str
    session_id: str
    query: str
    action_type: str
    prompt_version: str
    model_used: str
    latency_ms: int
    total_tokens: int
    pii_detected: bool
    created_at: str


class PaginatedAuditLogs(BaseModel):
    items: list[AuditLogResponse]
    total: int
    page: int
    page_size: int


@router.get("/", response_model=PaginatedAuditLogs)
async def list_audit_logs(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    action_type: str | None = None,
    session_id: str | None = None,
):
    q = select(AuditLog)

    # Advisors see only their own logs; admins see all
    if current_user.role != UserRole.ADMIN:
        q = q.where(AuditLog.user_id == current_user.id)

    if action_type:
        q = q.where(AuditLog.action_type == action_type)
    if session_id:
        q = q.where(AuditLog.session_id == session_id)

    # Count
    count_q = select(func.count()).select_from(q.subquery())
    total_result = await db.execute(count_q)
    total = total_result.scalar_one()

    # Paginate
    q = q.order_by(AuditLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(q)
    logs = result.scalars().all()

    return PaginatedAuditLogs(
        items=[
            AuditLogResponse(
                id=str(log.id),
                session_id=log.session_id,
                query=log.query[:200],  # Truncate for list view
                action_type=log.action_type,
                prompt_version=log.prompt_version,
                model_used=log.model_used,
                latency_ms=log.latency_ms,
                total_tokens=log.total_tokens,
                pii_detected=log.pii_detected,
                created_at=log.created_at.isoformat(),
            )
            for log in logs
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{log_id}")
async def get_audit_log(
    log_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Get full audit log entry including complete payload (admin or own)."""
    import uuid
    result = await db.execute(select(AuditLog).where(AuditLog.id == uuid.UUID(log_id)))
    log = result.scalar_one_or_none()

    if not log:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Audit log not found")

    if current_user.role != UserRole.ADMIN and log.user_id != current_user.id:
        from fastapi import HTTPException
        raise HTTPException(status_code=403, detail="Access denied")

    return {
        "id": str(log.id),
        "session_id": log.session_id,
        "query": log.query,
        "action_type": log.action_type,
        "prompt_version": log.prompt_version,
        "model_used": log.model_used,
        "llm_response": log.llm_response,
        "retrieved_chunk_ids": log.retrieved_chunk_ids,
        "reranked_chunk_ids": log.reranked_chunk_ids,
        "latency_ms": log.latency_ms,
        "prompt_tokens": log.prompt_tokens,
        "completion_tokens": log.completion_tokens,
        "total_tokens": log.total_tokens,
        "pii_detected": log.pii_detected,
        "pii_redacted": log.pii_redacted,
        "full_payload": log.full_payload,
        "created_at": log.created_at.isoformat(),
    }

