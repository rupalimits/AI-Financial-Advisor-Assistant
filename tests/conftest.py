"""Conftest — shared pytest fixtures."""

import pytest
# app.ingestion.parser is importable because conftest.py at root adds backend/ to sys.path
from app.ingestion.parser import ParsedDocument, ParsedSection


@pytest.fixture
def sample_parsed_doc() -> ParsedDocument:
    return ParsedDocument(
        filename="sample_10k.pdf",
        sections=[
            ParsedSection(
                text=(
                    "Revenue Overview: The company reported total net revenues of $45.3 billion "
                    "for the fiscal year ended December 31, 2023, representing an increase of "
                    "12.4% compared to $40.3 billion in 2022. Growth was primarily driven by "
                    "strong performance in the technology services segment."
                ),
                section_title="Financial Highlights",
                page_number=4,
                is_table=False,
            ),
            ParsedSection(
                text=(
                    "[TABLE]\n"
                    "Metric | 2023 | 2022 | Change\n"
                    "Total Revenue | $45.3B | $40.3B | +12.4%\n"
                    "Net Income | $8.2B | $7.1B | +15.5%\n"
                    "EPS | $5.42 | $4.68 | +15.8%\n"
                    "Operating Margin | 22.1% | 20.8% | +130bps"
                ),
                section_title="Key Financial Metrics",
                page_number=5,
                is_table=True,
            ),
            ParsedSection(
                text=(
                    "Risk Factors: The company faces several material risks including: market "
                    "volatility affecting asset valuations, credit risk from counterparty exposure, "
                    "regulatory changes in key jurisdictions, and cybersecurity threats to "
                    "operational systems. These risks could materially impact future performance."
                ),
                section_title="Risk Factors",
                page_number=12,
                is_table=False,
            ),
        ],
        total_pages=45,
    )
