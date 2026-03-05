"""
Full ingestion pipeline orchestrator.
parse → chunk → embed → upsert to pgvector
"""

import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.ingestion.parser import parse_document
from app.ingestion.chunker import chunk_document
from app.ingestion.embedder import async_embed_texts
from app.models.document import Document, DocumentStatus
from app.models.chunk import Chunk

logger = logging.getLogger(__name__)


async def run_ingestion_pipeline(
    document_id: uuid.UUID,
    db: AsyncSession,
) -> dict:
    """
    Full pipeline for a single document:
    1. Load document record from DB
    2. Parse file with Docling/pdfplumber
    3. Semantic-chunk all sections
    4. Batch-embed all chunks
    5. Upsert chunks + embeddings to DB
    6. Update document status to INDEXED
    """
    # ── 1. Load document record ───────────────────────────────────────────────
    result = await db.execute(select(Document).where(Document.id == document_id))
    doc = result.scalar_one_or_none()
    if not doc:
        raise ValueError(f"Document {document_id} not found.")

    # Mark as processing
    doc.status = DocumentStatus.PROCESSING
    await db.commit()

    try:
        # ── 2. Parse document ─────────────────────────────────────────────────
        logger.info(f"[{doc.filename}] Parsing...")
        parsed = parse_document(doc.file_path)

        # ── 3. Chunk ──────────────────────────────────────────────────────────
        logger.info(f"[{doc.filename}] Chunking...")
        text_chunks = chunk_document(parsed)

        if not text_chunks:
            raise ValueError("No chunks produced from document.")

        # ── 4. Embed all chunks ───────────────────────────────────────────────
        logger.info(f"[{doc.filename}] Embedding {len(text_chunks)} chunks...")
        texts = [chunk.text for chunk in text_chunks]
        embeddings = await async_embed_texts(texts)

        # ── 5. Delete old chunks (re-ingestion support) ───────────────────────
        old_chunks = await db.execute(select(Chunk).where(Chunk.document_id == document_id))
        for old_chunk in old_chunks.scalars().all():
            await db.delete(old_chunk)

        # ── 6. Upsert new chunks ──────────────────────────────────────────────
        db_chunks = []
        for text_chunk, embedding in zip(text_chunks, embeddings):
            db_chunk = Chunk(
                document_id=document_id,
                owner_id=doc.owner_id,
                text=text_chunk.text,
                chunk_index=text_chunk.chunk_index,
                token_count=text_chunk.token_count,
                section_title=text_chunk.section_title,
                page_number=text_chunk.page_number,
                is_table=text_chunk.is_table,
                embedding=embedding,
            )
            db.add(db_chunk)
            db_chunks.append(db_chunk)

        # ── 7. Update document status ─────────────────────────────────────────
        doc.status = DocumentStatus.INDEXED
        doc.total_chunks = len(db_chunks)
        doc.indexed_at = datetime.now(timezone.utc)
        doc.error_message = None

        await db.commit()

        logger.info(f"[{doc.filename}] ✅ Indexed {len(db_chunks)} chunks.")
        return {
            "document_id": str(document_id),
            "filename": doc.filename,
            "total_chunks": len(db_chunks),
            "status": "indexed",
        }

    except Exception as e:
        logger.error(f"[{doc.filename}] Ingestion failed: {e}", exc_info=True)
        doc.status = DocumentStatus.FAILED
        doc.error_message = str(e)
        await db.commit()
        raise


