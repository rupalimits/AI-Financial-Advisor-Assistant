"""
Hybrid retriever — combines pgvector cosine similarity with BM25 (rank-bm25).
Uses Reciprocal Rank Fusion (RRF) to merge the two ranked lists.

Security: all queries are filtered by owner_id — an advisor NEVER sees another
          advisor's documents.
"""

import logging
import uuid
from typing import Any

from rank_bm25 import BM25Okapi
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text

from app.config import settings
from app.ingestion.embedder import async_embed_query
from app.rag.state import RetrievedChunk

logger = logging.getLogger(__name__)


async def hybrid_retrieve(
    query: str,
    query_expansions: list[str],
    owner_id: str,
    db: AsyncSession,
    document_ids: list[str] | None = None,
    client_name: str | None = None,
    top_k: int | None = None,
) -> list[RetrievedChunk]:
    """
    Two-stage hybrid retrieval:
    1. Vector search (top-k * 2) + BM25 over candidates
    2. RRF fusion → top_k results
    """
    if top_k is None:
        top_k = settings.retrieval_top_k_initial

    # Combine original query with expansions for richer retrieval
    all_queries = [query] + query_expansions

    # ── Stage 1: Vector Search ────────────────────────────────────────────────
    # Embed the primary query (first expansion used if expansions exist)
    query_embedding = await async_embed_query(all_queries[0])

    vector_results = await _vector_search(
        embedding=query_embedding,
        owner_id=owner_id,
        db=db,
        document_ids=document_ids,
        client_name=client_name,
        limit=top_k * 2,
    )

    if not vector_results:
        logger.warning("Vector search returned 0 results.")
        return []

    # ── Stage 2: BM25 over vector candidates ─────────────────────────────────
    # Tokenize candidate texts
    candidate_texts = [r["text"] for r in vector_results]
    tokenized_corpus = [text.lower().split() for text in candidate_texts]
    bm25 = BM25Okapi(tokenized_corpus)

    # Score with all query variants, take max BM25 score per chunk
    bm25_scores_per_chunk = [0.0] * len(candidate_texts)
    for q in all_queries:
        scores = bm25.get_scores(q.lower().split())
        for i, score in enumerate(scores):
            bm25_scores_per_chunk[i] = max(bm25_scores_per_chunk[i], float(score))

    # Normalize BM25 scores to [0, 1]
    max_bm25 = max(bm25_scores_per_chunk) if any(s > 0 for s in bm25_scores_per_chunk) else 1.0
    if max_bm25 > 0:
        bm25_scores_per_chunk = [s / max_bm25 for s in bm25_scores_per_chunk]

    # ── Stage 3: RRF Fusion ───────────────────────────────────────────────────
    k = settings.rrf_k

    # Rank by vector score (already sorted descending by cosine similarity)
    vector_ranks = {r["chunk_id"]: rank + 1 for rank, r in enumerate(vector_results)}

    # Rank by BM25 score (descending)
    bm25_ranked = sorted(
        enumerate(bm25_scores_per_chunk), key=lambda x: x[1], reverse=True
    )
    bm25_ranks = {vector_results[i]["chunk_id"]: rank + 1 for rank, (i, _) in enumerate(bm25_ranked)}

    # Compute RRF scores
    rrf_scored: list[tuple[RetrievedChunk, float]] = []
    for i, chunk in enumerate(vector_results):
        cid = chunk["chunk_id"]
        v_rank = vector_ranks.get(cid, top_k * 2 + 1)
        b_rank = bm25_ranks.get(cid, top_k * 2 + 1)
        rrf_score = 1.0 / (k + v_rank) + 1.0 / (k + b_rank)

        enriched = RetrievedChunk(
            **chunk,
            bm25_score=bm25_scores_per_chunk[i],
            rrf_score=rrf_score,
            rerank_score=None,
        )
        rrf_scored.append((enriched, rrf_score))

    # Sort by RRF score, take top_k
    rrf_scored.sort(key=lambda x: x[1], reverse=True)
    top_chunks = [chunk for chunk, _ in rrf_scored[:top_k]]

    logger.info(f"Hybrid retrieval: {len(top_chunks)} chunks returned for query '{query[:60]}...'")
    return top_chunks


async def _vector_search(
    embedding: list[float],
    owner_id: str,
    db: AsyncSession,
    document_ids: list[str] | None,
    client_name: str | None,
    limit: int,
) -> list[RetrievedChunk]:
    """
    pgvector cosine similarity search with metadata filters.
    Uses the HNSW index for sub-millisecond ANN search.
    """
    # Build dynamic SQL with security filter (owner_id is ALWAYS applied)
    filters = ["c.owner_id = :owner_id"]
    params: dict[str, Any] = {"owner_id": uuid.UUID(owner_id), "limit": limit}

    if document_ids:
        # Cast string IDs to UUID
        doc_uuids = [uuid.UUID(did) for did in document_ids]
        filters.append("c.document_id = ANY(:doc_ids)")
        params["doc_ids"] = doc_uuids

    if client_name:
        filters.append("d.client_name ILIKE :client_name")
        params["client_name"] = f"%{client_name}%"

    where_clause = " AND ".join(filters)

    # Build embedding literal for pgvector
    embedding_str = "[" + ",".join(str(x) for x in embedding) + "]"

    sql = text(f"""
        SELECT
            c.id::text AS chunk_id,
            c.document_id::text AS document_id,
            c.text,
            c.section_title,
            c.page_number,
            c.is_table,
            1 - (c.embedding <=> :embedding::vector) AS vector_score
        FROM chunks c
        JOIN documents d ON d.id = c.document_id
        WHERE {where_clause}
            AND c.embedding IS NOT NULL
        ORDER BY c.embedding <=> :embedding::vector
        LIMIT :limit
    """)

    params["embedding"] = embedding_str

    result = await db.execute(sql, params)
    rows = result.fetchall()

    return [
        RetrievedChunk(
            chunk_id=row.chunk_id,
            document_id=row.document_id,
            text=row.text,
            section_title=row.section_title,
            page_number=row.page_number,
            is_table=row.is_table,
            vector_score=float(row.vector_score),
            bm25_score=0.0,  # Will be filled after BM25 scoring
            rrf_score=0.0,   # Will be filled after RRF
            rerank_score=None,
        )
        for row in rows
    ]



