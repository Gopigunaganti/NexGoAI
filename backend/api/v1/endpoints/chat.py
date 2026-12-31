import json
import logging
from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.v1.dependencies import get_current_user
from backend.services.chat import (
    MODEL_NAME,
    generate_chat_reply,
    load_recent_history,
    stream_chat_reply,
)
from backend.services.conversations import conversation_exists
from backend.db.session import get_db
from backend.models import User
from backend.schemas import ChatRequest, ChatResponse

router = APIRouter(prefix="/api/v1")
logger = logging.getLogger(__name__)


async def _resolve_conversation_id(
    db: AsyncSession,
    user_id: str,
    requested_id: Optional[str],
) -> str:
    if not requested_id:
        return str(uuid4())
    try:
        exists = await conversation_exists(db, user_id, requested_id)
    except Exception:
        logger.exception("Failed to verify conversation ownership")
        raise HTTPException(
            status_code=503,
            detail="Unable to load conversation history.",
        ) from None
    if not exists:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return requested_id


@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    conversation_id = await _resolve_conversation_id(
        db,
        user.id,
        request.conversation_id,
    )

    try:
        answer = await generate_chat_reply(
            db,
            user.id,
            conversation_id,
            request.message,
            request.document_ids,
        )
        return ChatResponse(
            conversation_id=conversation_id,
            message=answer,
            model=MODEL_NAME,
        )
    except Exception:
        logger.exception("Chat request failed")
        raise HTTPException(
            status_code=503,
            detail="The AI service or database is temporarily unavailable.",
        )


@router.post("/chat/stream")
async def chat_stream(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    conversation_id = await _resolve_conversation_id(
        db,
        user.id,
        request.conversation_id,
    )

    try:
        history = await load_recent_history(db, user.id, conversation_id)
    except Exception:
        logger.exception("Failed to load conversation history")
        raise HTTPException(
            status_code=503,
            detail="Unable to load conversation history.",
        )

    async def event_stream():
        yield "event: conversation_id\n"
        yield "data: " + json.dumps({
            "conversation_id": conversation_id,
        }) + "\n\n"

        try:
            async for chunk in stream_chat_reply(
                db,
                user.id,
                conversation_id,
                request.message,
                history,
                request.document_ids,
            ):
                yield "event: token\n"
                yield "data: " + json.dumps({"text": chunk}) + "\n\n"

            yield "event: done\n"
            yield "data: " + json.dumps({
                "conversation_id": conversation_id,
                "model": MODEL_NAME,
            }) + "\n\n"

        except Exception:
            logger.exception("Streaming or database save failed")
            yield "event: error\n"
            yield "data: " + json.dumps({
                "detail": "The AI service or database failed during streaming.",
            }) + "\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
