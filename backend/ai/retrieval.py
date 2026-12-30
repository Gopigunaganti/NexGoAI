from collections.abc import Sequence
from typing import Protocol

from backend.core.config import get_settings


MAX_RETRIEVED_CHUNKS = get_settings().rag_top_k


class _Document(Protocol):
    filename: str


class _RetrievedChunk(Protocol):
    document: _Document
    page_number: int
    content: str


def format_context(chunks: Sequence[_RetrievedChunk]) -> str:
    if not chunks:
        return ""
    return "\n\n".join(
        f"[{chunk.document.filename}, p. {chunk.page_number}]\n{chunk.content}"
        for chunk in chunks
    )


def format_source_citations(chunks: Sequence[_RetrievedChunk]) -> str:
    sources = []
    seen = set()
    for chunk in chunks:
        source = (chunk.document.filename, chunk.page_number)
        if source not in seen:
            seen.add(source)
            sources.append(source)

    if not sources:
        return ""
    citations = "; ".join(
        f"{filename} (p. {page_number})"
        for filename, page_number in sources
    )
    return f"\n\nSources: {citations}"
