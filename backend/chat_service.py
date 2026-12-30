import asyncio
from collections.abc import AsyncIterator
from typing import Iterator, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from backend.repositories import conversations
from backend.retrieval import format_source_citations, retrieve_relevant_chunks
from backend.services import generate_response, stream_response

MAX_HISTORY_MESSAGES = 10


async def _document_context(
    db: AsyncSession,
    message: str,
    document_ids: list[str],
) -> tuple[str, str]:
    chunks = await retrieve_relevant_chunks(db, message, document_ids)
    context = "\n\n".join(
        f"[{chunk.document.filename}, page {chunk.page_number}]\n{chunk.content}"
        for chunk in chunks
    )
    return context, format_source_citations(chunks)


async def load_recent_history(
    db: AsyncSession,
    conversation_id: str,
) -> list[dict[str, str]]:
    history = await conversations.load_history(db, conversation_id)
    return history[-MAX_HISTORY_MESSAGES:]


async def generate_chat_reply(
    db: AsyncSession,
    conversation_id: str,
    message: str,
    document_ids: Optional[list[str]] = None,
) -> str:
    history = await load_recent_history(db, conversation_id)
    context, citations = await _document_context(db, message, document_ids or [])
    answer = await asyncio.to_thread(
        generate_response,
        message=message,
        history=history,
        context=context,
    )
    answer += citations
    await conversations.save_exchange(conversation_id, message, answer)
    return answer


def _next_chunk(iterator: Iterator[str]) -> tuple[bool, str]:
    try:
        return True, next(iterator)
    except StopIteration:
        return False, ""


async def stream_chat_reply(
    db: AsyncSession,
    conversation_id: str,
    message: str,
    history: list[dict[str, str]],
    document_ids: Optional[list[str]] = None,
) -> AsyncIterator[str]:
    context, citations = await _document_context(db, message, document_ids or [])
    full_answer = ""
    iterator = iter(stream_response(message, history, context))

    while True:
        has_chunk, chunk = await asyncio.to_thread(_next_chunk, iterator)
        if not has_chunk:
            break
        full_answer += chunk
        yield chunk

    if citations:
        full_answer += citations
        yield citations

    await conversations.save_exchange(
        conversation_id,
        message,
        full_answer,
    )
