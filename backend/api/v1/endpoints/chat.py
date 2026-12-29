import json
import logging
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from backend.chat_service import (
    generate_chat_reply,
    load_recent_history,
    stream_chat_reply,
)
from backend.db_session import get_db
from backend.schemas import ChatRequest, ChatResponse
from backend.services import MODEL_NAME

router = APIRouter(prefix="/api/v1")
logger = logging.getLogger(__name__)


@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db),
):
    conversation_id = request.conversation_id or str(uuid4())

    try:
        answer = await generate_chat_reply(
            db,
            conversation_id,
            request.message,
            document_ids=request.document_ids,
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
):
    conversation_id = request.conversation_id or str(uuid4())

    try:
        history = await load_recent_history(db, conversation_id)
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
            if request.document_ids:
                stream = stream_chat_reply(
                    conversation_id,
                    request.message,
                    history,
                    db=db,
                    document_ids=request.document_ids,
                )
            else:
                stream = stream_chat_reply(
                    conversation_id,
                    request.message,
                    history,
                )
            async for chunk in stream:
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
