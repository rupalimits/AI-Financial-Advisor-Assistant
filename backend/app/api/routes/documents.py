"""
Document upload, ingestion trigger, list, and delete routes.
"""

import uuid
import shutil
import asyncio
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.models.document import Document, DocumentStatus, DocumentType
from app.ingestion.pipeline import run_ingestion_pipeline
from app.config import settings

router = APIRouter(prefix="/documents", tags=["documents"])

ALLOWED_MIME_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "text/plain",
}


class DocumentResponse(BaseModel):
    id: str
    filename: str
    original_filename: str
    document_type: str
    status: str
    total_chunks: int
    client_name: str | None
    ticker: str | None
    file_size_bytes: int
    created_at: str
    indexed_at: str | None

    model_config = {"from_attributes": True}


@router.post("/upload", response_model=DocumentResponse, status_code=201)
async def upload_document(
    background_tasks: BackgroundTasks,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    file: UploadFile = File(...),
    document_type: DocumentType = Form(DocumentType.OTHER),
    client_name: str | None = Form(None),
    ticker: str | None = Form(None),
    description: str | None = Form(None),
    auto_ingest: bool = Form(True),
):
    # Validate file size
    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    content = await file.read()
    if len(content) > max_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.max_upload_size_mb}MB limit")

    # Validate MIME type
    mime = file.content_type or "application/octet-stream"
    if mime not in ALLOWED_MIME_TYPES:
        raise HTTPException(status_code=415, detail=f"Unsupported file type: {mime}")

    # Save to disk
    upload_dir = Path(settings.data_dir) / "uploads" / str(current_user.id)
    upload_dir.mkdir(parents=True, exist_ok=True)

    doc_id = uuid.uuid4()
    suffix = Path(file.filename or "file").suffix
    saved_filename = f"{doc_id}{suffix}"
    file_path = upload_dir / saved_filename

    with open(file_path, "wb") as f:
        f.write(content)

    # Create DB record
    doc = Document(
        id=doc_id,
        owner_id=current_user.id,
        filename=saved_filename,
        original_filename=file.filename or saved_filename,
        file_path=str(file_path),
        file_size_bytes=len(content),
        mime_type=mime,
        document_type=document_type,
        status=DocumentStatus.PENDING,
        client_name=client_name,
        ticker=ticker,
        description=description,
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)

    # Kick off background ingestion
    if auto_ingest:
        background_tasks.add_task(_ingest_background, doc_id=doc_id)

    return _doc_to_response(doc)


async def _ingest_background(doc_id: uuid.UUID):
    """Background task for ingestion with its own DB session."""
    from app.core.database import AsyncSessionLocal
    async with AsyncSessionLocal() as db:
        try:
            await run_ingestion_pipeline(document_id=doc_id, db=db)
        except Exception as e:
            import logging
            logging.getLogger(__name__).error(f"Background ingestion failed for {doc_id}: {e}")


@router.post("/{document_id}/ingest", response_model=DocumentResponse)
async def trigger_ingest(
    document_id: str,
    background_tasks: BackgroundTasks,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    doc = await _get_owned_doc(document_id, current_user, db)
    background_tasks.add_task(_ingest_background, doc_id=doc.id)
    doc.status = DocumentStatus.PROCESSING
    await db.commit()
    await db.refresh(doc)
    return _doc_to_response(doc)


@router.get("/", response_model=list[DocumentResponse])
async def list_documents(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    client_name: str | None = None,
    status: DocumentStatus | None = None,
):
    q = select(Document).where(Document.owner_id == current_user.id)
    if client_name:
        q = q.where(Document.client_name.ilike(f"%{client_name}%"))
    if status:
        q = q.where(Document.status == status)
    q = q.order_by(Document.created_at.desc())

    result = await db.execute(q)
    return [_doc_to_response(doc) for doc in result.scalars().all()]


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    doc = await _get_owned_doc(document_id, current_user, db)
    return _doc_to_response(doc)


@router.delete("/{document_id}", status_code=204)
async def delete_document(
    document_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    doc = await _get_owned_doc(document_id, current_user, db)
    # Delete file from disk
    try:
        Path(doc.file_path).unlink(missing_ok=True)
    except Exception:
        pass
    await db.delete(doc)
    await db.commit()


# ── Helpers ────────────────────────────────────────────────────────────────────

async def _get_owned_doc(doc_id: str, user: User, db: AsyncSession) -> Document:
    result = await db.execute(
        select(Document).where(Document.id == uuid.UUID(doc_id), Document.owner_id == user.id)
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


def _doc_to_response(doc: Document) -> DocumentResponse:
    return DocumentResponse(
        id=str(doc.id),
        filename=doc.filename,
        original_filename=doc.original_filename,
        document_type=doc.document_type.value,
        status=doc.status.value,
        total_chunks=doc.total_chunks,
        client_name=doc.client_name,
        ticker=doc.ticker,
        file_size_bytes=doc.file_size_bytes,
        created_at=doc.created_at.isoformat(),
        indexed_at=doc.indexed_at.isoformat() if doc.indexed_at else None,
    )

