"""
AuditLog ORM model — append-only log of every RAG interaction.
Stores complete context for compliance and replay.
"""

import uuid
from datetime import datetime, timezone
from sqlalchemy import String, DateTime, ForeignKey, Text, Integer, JSON, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4, server_default="uuid_generate_v4()"
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    session_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)

    # Request
    query: Mapped[str] = mapped_column(Text, nullable=False)
    action_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)  # "rag_query", "summarize", etc.

    # RAG Pipeline tracking
    prompt_version: Mapped[str] = mapped_column(String(64), nullable=False)
    retrieved_chunk_ids: Mapped[list] = mapped_column(JSON, default=list)
    reranked_chunk_ids: Mapped[list] = mapped_column(JSON, default=list)

    # Response
    llm_response: Mapped[str] = mapped_column(Text, nullable=True)
    model_used: Mapped[str] = mapped_column(String(128), nullable=False)

    # Metrics
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0)

    # Security flags
    pii_detected: Mapped[bool] = mapped_column(Boolean, default=False)
    pii_redacted: Mapped[bool] = mapped_column(Boolean, default=False)

    # Full payload for replay
    full_payload: Mapped[dict] = mapped_column(JSON, default=dict)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True
    )

    # Relationships
    user: Mapped["User"] = relationship(back_populates="audit_logs")  # noqa: F821

