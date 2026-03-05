"""
Embedder — generates vector embeddings for text chunks.
Supports OpenAI text-embedding-3-large and Ollama nomic-embed-text.
Uses batching for efficiency.
"""

import logging
from typing import Any

from app.config import settings

logger = logging.getLogger(__name__)

# Batch size for embedding API calls
EMBED_BATCH_SIZE = 100


def embed_texts(texts: list[str]) -> list[list[float]]:
    """
    Embed a list of texts. Returns list of embedding vectors.
    Automatically batches to avoid API limits.
    """
    if not texts:
        return []

    all_embeddings: list[list[float]] = []

    for i in range(0, len(texts), EMBED_BATCH_SIZE):
        batch = texts[i: i + EMBED_BATCH_SIZE]
        logger.debug(f"Embedding batch {i // EMBED_BATCH_SIZE + 1}: {len(batch)} texts")
        batch_embeddings = _embed_batch(batch)
        all_embeddings.extend(batch_embeddings)

    return all_embeddings


def embed_query(text: str) -> list[float]:
    """Embed a single query string (used at retrieval time)."""
    results = embed_texts([text])
    return results[0] if results else []


def _embed_batch(texts: list[str]) -> list[list[float]]:
    if settings.llm_provider == "openai":
        return _embed_openai(texts)
    elif settings.llm_provider == "ollama":
        return _embed_ollama(texts)
    else:
        raise ValueError(f"Unknown LLM provider: {settings.llm_provider}")


def _embed_openai(texts: list[str]) -> list[list[float]]:
    from openai import OpenAI

    client = OpenAI(api_key=settings.openai_api_key)
    response = client.embeddings.create(
        model=settings.openai_embedding_model,
        input=texts,
        dimensions=settings.openai_embedding_dimensions,
        encoding_format="float",
    )
    # Sort by index to preserve order
    sorted_data = sorted(response.data, key=lambda x: x.index)
    return [item.embedding for item in sorted_data]


def _embed_ollama(texts: list[str]) -> list[list[float]]:
    """Embed using Ollama's local embedding endpoint (one at a time)."""
    import httpx

    embeddings = []
    for text in texts:
        response = httpx.post(
            f"{settings.ollama_base_url}/api/embeddings",
            json={"model": settings.ollama_embedding_model, "prompt": text},
            timeout=60.0,
        )
        response.raise_for_status()
        embeddings.append(response.json()["embedding"])
    return embeddings


# ── Async versions for use in FastAPI ─────────────────────────────────────────

async def async_embed_texts(texts: list[str]) -> list[list[float]]:
    """Async batch embedding for use in async FastAPI routes."""
    if not texts:
        return []

    all_embeddings: list[list[float]] = []
    for i in range(0, len(texts), EMBED_BATCH_SIZE):
        batch = texts[i: i + EMBED_BATCH_SIZE]
        batch_embeddings = await _async_embed_batch(batch)
        all_embeddings.extend(batch_embeddings)
    return all_embeddings


async def async_embed_query(text: str) -> list[float]:
    results = await async_embed_texts([text])
    return results[0] if results else []


async def _async_embed_batch(texts: list[str]) -> list[list[float]]:
    if settings.llm_provider == "openai":
        return await _async_embed_openai(texts)
    elif settings.llm_provider == "ollama":
        return await _async_embed_ollama(texts)
    raise ValueError(f"Unknown LLM provider: {settings.llm_provider}")


async def _async_embed_openai(texts: list[str]) -> list[list[float]]:
    from openai import AsyncOpenAI

    client = AsyncOpenAI(api_key=settings.openai_api_key)
    response = await client.embeddings.create(
        model=settings.openai_embedding_model,
        input=texts,
        dimensions=settings.openai_embedding_dimensions,
        encoding_format="float",
    )
    sorted_data = sorted(response.data, key=lambda x: x.index)
    return [item.embedding for item in sorted_data]


async def _async_embed_ollama(texts: list[str]) -> list[list[float]]:
    import httpx

    async with httpx.AsyncClient() as client:
        embeddings = []
        for text in texts:
            response = await client.post(
                f"{settings.ollama_base_url}/api/embeddings",
                json={"model": settings.ollama_embedding_model, "prompt": text},
                timeout=60.0,
            )
            response.raise_for_status()
            embeddings.append(response.json()["embedding"])
    return embeddings

