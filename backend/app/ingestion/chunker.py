"""
Semantic chunker — splits parsed document sections into embedding-ready chunks.

Strategy:
  1. For regular text: semantic breakpoint detection using sentence cosine similarity.
     If sentence-transformers not available or section is small, falls back to
     token-window chunking with overlap.
  2. For tables: each table is kept as a single chunk (never split).
  3. Chunk metadata (section_title, page_number, is_table, chunk_index) preserved.
"""

import logging
import re
from dataclasses import dataclass, field

import tiktoken

from app.config import settings
from app.ingestion.parser import ParsedDocument, ParsedSection

logger = logging.getLogger(__name__)

# Use cl100k_base tokenizer (matches GPT-4o and text-embedding-3-large)
_tokenizer = tiktoken.get_encoding("cl100k_base")


@dataclass
class TextChunk:
    text: str
    chunk_index: int
    section_title: str | None = None
    page_number: int | None = None
    is_table: bool = False
    token_count: int = 0
    metadata: dict = field(default_factory=dict)


def count_tokens(text: str) -> int:
    return len(_tokenizer.encode(text))


def chunk_document(parsed_doc: ParsedDocument) -> list[TextChunk]:
    """
    Main entry point — returns all chunks for a parsed document.
    """
    chunks: list[TextChunk] = []
    chunk_index = 0

    for section in parsed_doc.sections:
        if not section.text or not section.text.strip():
            continue

        if section.is_table:
            # Tables are atomic — never split
            token_count = count_tokens(section.text)
            chunks.append(TextChunk(
                text=section.text.strip(),
                chunk_index=chunk_index,
                section_title=section.section_title,
                page_number=section.page_number,
                is_table=True,
                token_count=token_count,
            ))
            chunk_index += 1
        else:
            # Regular text — semantic or token chunking
            section_chunks = _chunk_text_section(section, start_index=chunk_index)
            chunks.extend(section_chunks)
            chunk_index += len(section_chunks)

    logger.info(f"Chunked '{parsed_doc.filename}' into {len(chunks)} chunks.")
    return chunks


def _chunk_text_section(section: ParsedSection, start_index: int) -> list[TextChunk]:
    """
    Chunk a text section using semantic breakpoints.
    Falls back to token-window if section is short or sentence-transformers unavailable.
    """
    text = section.text.strip()
    token_count = count_tokens(text)

    # Short section — no need to split
    if token_count <= settings.chunk_size_tokens:
        return [TextChunk(
            text=text,
            chunk_index=start_index,
            section_title=section.section_title,
            page_number=section.page_number,
            is_table=False,
            token_count=token_count,
        )]

    # Try semantic chunking, fall back to token-window
    try:
        return _semantic_chunk(section, start_index)
    except Exception as e:
        logger.warning(f"Semantic chunking failed: {e}. Using token-window fallback.")
        return _token_window_chunk(section, start_index)


def _semantic_chunk(section: ParsedSection, start_index: int) -> list[TextChunk]:
    """
    Semantic chunking via sentence-level cosine similarity breakpoints.
    Groups sentences into chunks, breaking where similarity drops below threshold.
    """
    from sentence_transformers import SentenceTransformer
    import numpy as np

    # Small fast model just for breakpoint detection (not the final embedding model)
    model = SentenceTransformer("all-MiniLM-L6-v2")

    sentences = _split_into_sentences(section.text)
    if len(sentences) < 3:
        return _token_window_chunk(section, start_index)

    # Embed all sentences
    embeddings = model.encode(sentences, batch_size=32, show_progress_bar=False)

    # Compute cosine similarities between consecutive sentences
    similarities = []
    for i in range(len(embeddings) - 1):
        a, b = embeddings[i], embeddings[i + 1]
        cos_sim = float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-8))
        similarities.append(cos_sim)

    # Breakpoints: where similarity drops below the mean - std
    mean_sim = float(np.mean(similarities))
    std_sim = float(np.std(similarities))
    threshold = mean_sim - 0.5 * std_sim

    # Group sentences into chunks
    chunks: list[TextChunk] = []
    current_sentences: list[str] = [sentences[0]]
    chunk_index = start_index

    for i, sim in enumerate(similarities):
        next_sentence = sentences[i + 1]
        current_text = " ".join(current_sentences + [next_sentence])
        current_tokens = count_tokens(current_text)

        should_break = (sim < threshold) or (current_tokens > settings.chunk_size_tokens)

        if should_break and len(current_sentences) >= 2:
            text = " ".join(current_sentences).strip()
            chunks.append(TextChunk(
                text=text,
                chunk_index=chunk_index,
                section_title=section.section_title,
                page_number=section.page_number,
                is_table=False,
                token_count=count_tokens(text),
            ))
            chunk_index += 1
            # Overlap: carry last N sentences into next chunk
            overlap_count = _overlap_sentence_count(current_sentences)
            current_sentences = current_sentences[-overlap_count:] + [next_sentence]
        else:
            current_sentences.append(next_sentence)

    # Remaining sentences
    if current_sentences:
        text = " ".join(current_sentences).strip()
        if text:
            chunks.append(TextChunk(
                text=text,
                chunk_index=chunk_index,
                section_title=section.section_title,
                page_number=section.page_number,
                is_table=False,
                token_count=count_tokens(text),
            ))

    return chunks


def _token_window_chunk(section: ParsedSection, start_index: int) -> list[TextChunk]:
    """
    Fixed token-window chunking with overlap as fallback.
    """
    tokens = _tokenizer.encode(section.text)
    chunk_size = settings.chunk_size_tokens
    overlap = settings.chunk_overlap_tokens
    chunks: list[TextChunk] = []
    chunk_index = start_index

    start = 0
    while start < len(tokens):
        end = min(start + chunk_size, len(tokens))
        chunk_tokens = tokens[start:end]
        text = _tokenizer.decode(chunk_tokens).strip()
        if text:
            chunks.append(TextChunk(
                text=text,
                chunk_index=chunk_index,
                section_title=section.section_title,
                page_number=section.page_number,
                is_table=False,
                token_count=len(chunk_tokens),
            ))
            chunk_index += 1
        start += chunk_size - overlap

    return chunks


def _split_into_sentences(text: str) -> list[str]:
    """Split text into sentences using regex."""
    # Split on sentence-ending punctuation followed by whitespace
    sentence_pattern = re.compile(r'(?<=[.!?])\s+(?=[A-Z])')
    sentences = sentence_pattern.split(text)
    # Filter empty and very short sentences
    return [s.strip() for s in sentences if len(s.strip()) > 20]


def _overlap_sentence_count(sentences: list[str]) -> int:
    """Determine how many sentences to carry over for overlap target."""
    overlap_target = settings.chunk_overlap_tokens
    total = 0
    count = 0
    for sent in reversed(sentences):
        total += count_tokens(sent)
        count += 1
        if total >= overlap_target:
            break
    return max(1, count)

