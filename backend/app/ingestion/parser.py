"""
Document parser using Docling (primary) with pdfplumber fallback.
Extracts text, tables, and structural metadata from PDFs/DOCX/XLSX.
"""

import logging
from pathlib import Path
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class ParsedSection:
    """A single extracted section from a document."""
    text: str
    section_title: str | None = None
    page_number: int | None = None
    is_table: bool = False
    metadata: dict = field(default_factory=dict)


@dataclass
class ParsedDocument:
    """Full parsed output from a document."""
    filename: str
    sections: list[ParsedSection] = field(default_factory=list)
    total_pages: int = 0
    metadata: dict = field(default_factory=dict)


def parse_document(file_path: str | Path) -> ParsedDocument:
    """
    Main entry point. Tries Docling first, falls back to pdfplumber for PDFs.
    """
    path = Path(file_path)
    suffix = path.suffix.lower()

    try:
        return _parse_with_docling(path)
    except Exception as e:
        logger.warning(f"Docling failed for {path.name}: {e}. Falling back to pdfplumber.")
        if suffix == ".pdf":
            return _parse_with_pdfplumber(path)
        raise


def _parse_with_docling(path: Path) -> ParsedDocument:
    """Parse using Docling — layout-aware, table-extraction, hierarchy-preserving."""
    from docling.document_converter import DocumentConverter
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import PdfFormatOption

    pipeline_options = PdfPipelineOptions()
    pipeline_options.do_ocr = False  # Skip OCR for speed; enable for scanned docs
    pipeline_options.do_table_structure = True

    converter = DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)
        }
    )

    result = converter.convert(str(path))
    doc = result.document

    sections: list[ParsedSection] = []
    current_title: str | None = None

    for element, _level in doc.iterate_items():
        # Section headings
        if hasattr(element, "label") and "heading" in str(element.label).lower():
            current_title = element.text if hasattr(element, "text") else None

        # Text paragraphs
        elif hasattr(element, "text") and element.text and not _is_table_element(element):
            page_num = _get_page_number(element)
            sections.append(ParsedSection(
                text=element.text.strip(),
                section_title=current_title,
                page_number=page_num,
                is_table=False,
            ))

        # Tables — export as both markdown and summary hint
        elif _is_table_element(element):
            try:
                table_text = element.export_to_markdown()
                page_num = _get_page_number(element)
                sections.append(ParsedSection(
                    text=f"[TABLE]\n{table_text}",
                    section_title=current_title,
                    page_number=page_num,
                    is_table=True,
                ))
            except Exception:
                pass  # Skip malformed tables

    total_pages = getattr(doc, "num_pages", 0) or len(
        {s.page_number for s in sections if s.page_number is not None}
    )

    return ParsedDocument(
        filename=path.name,
        sections=sections,
        total_pages=total_pages,
        metadata={"parser": "docling", "path": str(path)},
    )


def _parse_with_pdfplumber(path: Path) -> ParsedDocument:
    """Fallback PDF parser using pdfplumber."""
    import pdfplumber

    sections: list[ParsedSection] = []

    with pdfplumber.open(str(path)) as pdf:
        total_pages = len(pdf.pages)
        for page_num, page in enumerate(pdf.pages, start=1):
            # Extract tables first
            tables = page.extract_tables()
            for table in tables:
                rows = [" | ".join(str(cell or "") for cell in row) for row in table if row]
                table_text = "\n".join(rows)
                if table_text.strip():
                    sections.append(ParsedSection(
                        text=f"[TABLE]\n{table_text}",
                        page_number=page_num,
                        is_table=True,
                    ))

            # Extract remaining text (remove table bboxes)
            text = page.extract_text(x_tolerance=3, y_tolerance=3)
            if text and text.strip():
                sections.append(ParsedSection(
                    text=text.strip(),
                    page_number=page_num,
                    is_table=False,
                ))

    return ParsedDocument(
        filename=path.name,
        sections=sections,
        total_pages=total_pages,
        metadata={"parser": "pdfplumber", "path": str(path)},
    )


def _is_table_element(element) -> bool:
    label = str(getattr(element, "label", "")).lower()
    return "table" in label


def _get_page_number(element) -> int | None:
    try:
        prov = element.prov
        if prov and len(prov) > 0:
            return prov[0].page_no
    except Exception:
        pass
    return None

