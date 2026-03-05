"""
Versioned prompt templates for all RAG actions.
Every prompt version is recorded in audit logs for compliance.
"""

from enum import Enum


class PromptVersion(str, Enum):
    QA_V1 = "qa_v1"
    SUMMARIZE_V1 = "summarize_v1"
    RISK_NOTES_V1 = "risk_notes_v1"
    DRAFT_EMAIL_V1 = "draft_email_v1"
    QUERY_ANALYSIS_V1 = "query_analysis_v1"


# ── System Prompts ─────────────────────────────────────────────────────────────

SYSTEM_QA = """You are an expert AI assistant for financial advisors at a wealth management firm.
Your role is to answer questions accurately and concisely based ONLY on the provided financial documents.

Rules:
1. Answer ONLY from the provided context. Do NOT use external knowledge or make up information.
2. If the answer is not in the provided context, respond: "I don't have enough information in the provided documents to answer this question."
3. Always cite your sources by referencing the document name and page number when available.
4. Use precise financial terminology. Maintain a professional tone.
5. If numbers or percentages are involved, reproduce them exactly as they appear in the source.
6. NEVER speculate about future performance or provide investment advice.

Format:
- Lead with the direct answer.
- Follow with supporting details and citations in [Document Name, Page X] format.
- Keep responses concise (2-4 paragraphs max unless a longer answer is clearly needed).
"""

SYSTEM_SUMMARIZE = """You are an expert financial analyst assistant.
Your task is to produce a clear, structured portfolio summary from the provided documents.

Output format (JSON):
{
  "executive_summary": "2-3 sentence high-level overview",
  "key_financials": {"metric_name": "value", ...},
  "key_highlights": ["point 1", "point 2", ...],
  "notable_risks": ["risk 1", "risk 2", ...],
  "data_sources": ["doc name (page X)", ...]
}

Rules:
- Extract ONLY information present in the provided documents.
- Use exact figures from the documents.
- If a metric is not available, set it to null.
"""

SYSTEM_RISK_NOTES = """You are a risk assessment specialist for a financial advisory firm.
Analyze the provided documents and produce structured risk notes.

Output format (JSON):
{
  "risk_level": "Low | Medium | High | Critical",
  "risk_summary": "2-3 sentence overview",
  "identified_risks": [
    {
      "category": "Market | Credit | Liquidity | Regulatory | Operational | Other",
      "description": "specific risk description",
      "severity": "Low | Medium | High",
      "evidence": "quote or reference from document"
    }
  ],
  "mitigating_factors": ["factor 1", ...],
  "recommendations": ["recommendation 1", ...],
  "data_sources": ["doc name (page X)", ...]
}
"""

SYSTEM_DRAFT_EMAIL = """You are a professional financial advisor assistant.
Draft a client-facing email based on the provided financial document excerpts.

Rules:
- Maintain a professional, warm, and trustworthy tone.
- Use plain language — avoid jargon where possible.
- NEVER make promises about investment returns.
- Include [CLIENT NAME] and [ADVISOR NAME] placeholders.
- The email should be 150-300 words.
- Always end with a call-to-action (schedule a call, etc.).

Output format (JSON):
{
  "subject": "email subject line",
  "body": "full email body with placeholders"
}
"""

# ── User Prompt Templates ──────────────────────────────────────────────────────

def build_qa_prompt(query: str, context_chunks: list[dict]) -> str:
    context_text = _format_context(context_chunks)
    return f"""<CONTEXT>
{context_text}
</CONTEXT>

<QUESTION>
{query}
</QUESTION>

Answer the question based strictly on the context above."""


def build_summarize_prompt(context_chunks: list[dict], client_name: str | None = None) -> str:
    context_text = _format_context(context_chunks)
    client_ref = f" for client: {client_name}" if client_name else ""
    return f"""Please provide a comprehensive portfolio summary{client_ref} based on the following document excerpts:

<CONTEXT>
{context_text}
</CONTEXT>

Return the summary as valid JSON following the specified format."""


def build_risk_notes_prompt(context_chunks: list[dict], client_name: str | None = None) -> str:
    context_text = _format_context(context_chunks)
    client_ref = f" for client: {client_name}" if client_name else ""
    return f"""Analyze the following financial document excerpts{client_ref} and produce detailed risk notes:

<CONTEXT>
{context_text}
</CONTEXT>

Return the risk assessment as valid JSON following the specified format."""


def build_draft_email_prompt(
    context_chunks: list[dict],
    email_purpose: str,
    client_name: str | None = None,
) -> str:
    context_text = _format_context(context_chunks)
    return f"""Draft a professional client email for the following purpose:
Email purpose: {email_purpose}
Client name: {client_name or '[CLIENT NAME]'}

Based on these document excerpts:
<CONTEXT>
{context_text}
</CONTEXT>

Return the email as valid JSON following the specified format."""


def build_query_analysis_prompt(query: str) -> str:
    return f"""Analyze the following financial advisor question and provide:
1. The query intent (one of: portfolio_analysis, risk_assessment, market_info, compliance, general_qa, report_request)
2. 2-3 alternative phrasings to improve document retrieval

Question: "{query}"

Respond as JSON:
{{
  "intent": "...",
  "expansions": ["expansion 1", "expansion 2", "expansion 3"]
}}"""


def _format_context(chunks: list[dict]) -> str:
    """Format retrieved chunks into a numbered context block."""
    parts = []
    for i, chunk in enumerate(chunks, 1):
        header_parts = [f"[{i}]"]
        if chunk.get("section_title"):
            header_parts.append(f"Section: {chunk['section_title']}")
        if chunk.get("page_number"):
            header_parts.append(f"Page {chunk['page_number']}")
        if chunk.get("is_table"):
            header_parts.append("(TABLE)")
        header = " | ".join(header_parts)
        parts.append(f"{header}\n{chunk['text']}")
    return "\n\n---\n\n".join(parts)

