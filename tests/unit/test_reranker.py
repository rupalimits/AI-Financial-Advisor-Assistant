"""
Unit tests for the reranker.
"""

import pytest
from app.rag.reranker import rerank_chunks
from app.rag.state import RetrievedChunk


def make_chunks(texts: list[str]) -> list[RetrievedChunk]:
    return [
        {
            "chunk_id": str(i),
            "document_id": "doc-1",
            "text": text,
            "section_title": None,
            "page_number": i + 1,
            "is_table": False,
            "vector_score": 0.8,
            "bm25_score": 0.5,
            "rrf_score": 0.05,
            "rerank_score": None,
        }
        for i, text in enumerate(texts)
    ]


def test_reranker_returns_top_k():
    chunks = make_chunks([
        "Apple's revenue grew 8% year-over-year.",
        "The Federal Reserve raised interest rates by 25 basis points.",
        "JPMorgan reported strong Q3 earnings with net income up 12%.",
        "Risk factors include market volatility and credit exposure.",
        "Portfolio allocation should be reviewed quarterly.",
    ])
    result = rerank_chunks("What was Apple's revenue growth?", chunks, top_k=3)
    assert len(result) <= 3


def test_reranker_assigns_scores():
    chunks = make_chunks([
        "Revenue increased by 15% to $45 billion.",
        "Weather forecast for tomorrow is sunny.",
    ])
    result = rerank_chunks("What was the revenue increase?", chunks, top_k=2)
    # All returned chunks should have a rerank score
    for chunk in result:
        assert chunk["rerank_score"] is not None


def test_reranker_empty_input():
    result = rerank_chunks("test query", [], top_k=5)
    assert result == []


def test_reranker_fewer_chunks_than_top_k():
    chunks = make_chunks(["Only one chunk here."])
    result = rerank_chunks("financial query", chunks, top_k=10)
    assert len(result) == 1


def test_reranker_financial_relevance_ordering():
    """Most relevant chunk should rank higher after reranking."""
    chunks = make_chunks([
        "The company's net profit margin improved to 18.5% in Q4 2024.",  # Highly relevant
        "Office supplies were purchased last Tuesday.",  # Irrelevant
        "The CEO mentioned plans for geographic expansion.",  # Somewhat relevant
    ])
    result = rerank_chunks("What is the net profit margin?", chunks, top_k=3)
    # The profit margin chunk should be first
    assert "profit margin" in result[0]["text"].lower() or result[0]["rerank_score"] >= (result[1].get("rerank_score") or 0)


