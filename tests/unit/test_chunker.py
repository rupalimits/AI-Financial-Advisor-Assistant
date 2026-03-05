"""
Unit tests for the semantic chunker.
"""

import pytest
from app.ingestion.chunker import chunk_document, count_tokens, _token_window_chunk
from app.ingestion.parser import ParsedDocument, ParsedSection


def make_doc(texts: list[str], is_table: bool = False) -> ParsedDocument:
    return ParsedDocument(
        filename="test.pdf",
        sections=[
            ParsedSection(text=t, section_title="Test Section", page_number=i + 1, is_table=is_table)
            for i, t in enumerate(texts)
        ],
    )


def test_short_section_is_single_chunk():
    doc = make_doc(["This is a short paragraph that fits in one chunk."])
    chunks = chunk_document(doc)
    assert len(chunks) == 1
    assert chunks[0].text == "This is a short paragraph that fits in one chunk."


def test_table_section_is_atomic():
    doc = make_doc(["[TABLE]\nCol1 | Col2 | Col3\nA | B | C\nD | E | F"], is_table=True)
    chunks = chunk_document(doc)
    assert len(chunks) == 1
    assert chunks[0].is_table is True


def test_long_text_is_split():
    # Generate a text long enough to force splitting (> 512 tokens)
    long_text = " ".join([f"This is sentence number {i} in the financial report." for i in range(80)])
    doc = make_doc([long_text])
    chunks = chunk_document(doc)
    assert len(chunks) > 1


def test_chunk_token_counts_are_within_limit():
    long_text = " ".join([f"Sentence {i} about quarterly earnings and revenue growth." for i in range(100)])
    doc = make_doc([long_text])
    chunks = chunk_document(doc)
    from app.config import settings
    for chunk in chunks:
        # Allow some tolerance for overlap
        assert chunk.token_count <= settings.chunk_size_tokens + 50


def test_chunk_index_is_sequential():
    texts = [f"Paragraph {i}: " + "word " * 20 for i in range(5)]
    doc = make_doc(texts)
    chunks = chunk_document(doc)
    for i, chunk in enumerate(chunks):
        assert chunk.chunk_index == i


def test_empty_document_returns_no_chunks():
    doc = ParsedDocument(filename="empty.pdf", sections=[])
    chunks = chunk_document(doc)
    assert chunks == []


def test_section_title_preserved():
    section = ParsedSection(text="Some financial text here.", section_title="Revenue Analysis", page_number=3)
    doc = ParsedDocument(filename="test.pdf", sections=[section])
    chunks = chunk_document(doc)
    assert chunks[0].section_title == "Revenue Analysis"
    assert chunks[0].page_number == 3

