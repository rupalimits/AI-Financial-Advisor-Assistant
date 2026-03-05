"""
FlashRank cross-encoder reranker.
Takes top-k chunks from hybrid retrieval and reranks using a local cross-encoder.
Model: ms-marco-MiniLM-L-12-v2 (fast, no GPU, strong on retrieval tasks)
"""

import logging

from app.config import settings
from app.rag.state import RetrievedChunk

logger = logging.getLogger(__name__)

# Lazy-loaded reranker to avoid loading model at import time
_reranker = None


def _get_reranker():
    global _reranker
    if _reranker is None:
        from flashrank import Ranker
        _reranker = Ranker(model_name="ms-marco-MiniLM-L-12-v2", cache_dir="/tmp/flashrank")
        logger.info("FlashRank reranker loaded.")
    return _reranker


def rerank_chunks(
    query: str,
    chunks: list[RetrievedChunk],
    top_k: int | None = None,
) -> list[RetrievedChunk]:
    """
    Rerank chunks using FlashRank cross-encoder.
    Returns chunks sorted by rerank_score descending, limited to top_k.
    """
    if not chunks:
        return []

    if top_k is None:
        top_k = settings.retrieval_top_k_rerank

    try:
        from flashrank import RerankRequest

        ranker = _get_reranker()

        # Build passages list for FlashRank
        passages = [{"id": i, "text": chunk["text"]} for i, chunk in enumerate(chunks)]
        rerank_request = RerankRequest(query=query, passages=passages)
        ranked = ranker.rerank(rerank_request)

        # Map scores back to chunks
        score_map = {item["id"]: item["score"] for item in ranked}
        scored_chunks: list[RetrievedChunk] = []
        for i, chunk in enumerate(chunks):
            rerank_score = float(score_map.get(i, 0.0))
            scored_chunk: RetrievedChunk = {**chunk, "rerank_score": rerank_score}  # type: ignore[assignment]
            scored_chunks.append(scored_chunk)

        # Sort by rerank score descending
        scored_chunks.sort(key=lambda x: x["rerank_score"] or 0.0, reverse=True)
        result = scored_chunks[:top_k]

        logger.info(f"Reranked {len(chunks)} chunks → top {len(result)}")
        return result

    except Exception as e:
        logger.warning(f"Reranking failed: {e}. Returning RRF-sorted chunks as fallback.")
        return chunks[:top_k]


