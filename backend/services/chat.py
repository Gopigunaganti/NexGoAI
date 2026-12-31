import asyncio
from collections.abc import AsyncIterator
from typing import Iterator, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from backend.ai.embeddings import embed_query
from backend.ai.llm import (
    MODEL_NAME,
    generate_response,
    stream_response,
)
from backend.ai.retrieval import (
    MAX_RETRIEVED_CHUNKS,
    format_context,
    format_source_citations,
)
from backend.repositories import conversations, documents


MAX_HISTORY_MESSAGES = 10


async def _document_context(
    db: AsyncSession,
    user_id: str,
    message: str,
    document_ids: list[str],
) -> tuple[str, str]:
    if document_ids:
        query_vector = await asyncio.to_thread(embed_query, message)
        chunks = await documents.search_relevant_chunks(
            db,
            user_id,
            document_ids,
            query_vector,
            MAX_RETRIEVED_CHUNKS,
        )
    else:
        chunks = []
    return format_context(chunks), format_source_citations(chunks)


async def load_recent_history(
    db: AsyncSession,
    user_id: str,
    conversation_id: str,
) -> list[dict[str, str]]:
    history = await conversations.load_history(db, user_id, conversation_id)
    return history[-MAX_HISTORY_MESSAGES:]


async def generate_chat_reply(
    db: AsyncSession,
    user_id: str,
    conversation_id: str,
    message: str,
    document_ids: Optional[list[str]] = None,
) -> str:
    history = await load_recent_history(db, user_id, conversation_id)
    context, citations = await _document_context(
        db,
        user_id,
        message,
        document_ids or [],
    )
    answer = await asyncio.to_thread(
        generate_response,
        message=message,
        history=history,
        context=context,
    )
    answer += citations
    await conversations.save_exchange(
        db,
        user_id,
        conversation_id,
        message,
        answer,
    )
    return answer


def _next_chunk(iterator: Iterator[str]) -> tuple[bool, str]:
    try:
        return True, next(iterator)
    except StopIteration:
        return False, ""


async def stream_chat_reply(
    db: AsyncSession,
    user_id: str,
    conversation_id: str,
    message: str,
    history: list[dict[str, str]],
    document_ids: Optional[list[str]] = None,
) -> AsyncIterator[str]:
    context, citations = await _document_context(
        db,
        user_id,
        message,
        document_ids or [],
    )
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
        db,
        user_id,
        conversation_id,
        message,
        full_answer,
    )
