import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.conversation_service import (
    delete_conversation,
    get_conversation,
    list_conversations,
)
from backend.db_session import get_db
from backend.models import Conversation

router = APIRouter(prefix="/api/v1")
logger = logging.getLogger(__name__)


@router.get("/conversations")
async def list_conversations_endpoint(
    db: AsyncSession = Depends(get_db),
):
    return {"conversations": await list_conversations(db)}


@router.get("/conversations/{conversation_id}")
async def get_conversation_endpoint(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
):
    conversation = await get_conversation(db, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return conversation


@router.delete("/conversations")
async def clear_conversations_endpoint(
    db: AsyncSession = Depends(get_db),
):
    try:
        result = await db.execute(select(Conversation))
        conversations = result.scalars().all()
        for conversation in conversations:
            await db.delete(conversation)
        await db.commit()
    except Exception as exc:
        await db.rollback()
        logger.exception("Failed to clear conversations")
        raise HTTPException(
            status_code=503,
            detail="Unable to clear conversations.",
        ) from exc

    return {
        "message": "All conversations cleared successfully.",
        "deleted_count": len(conversations),
    }


@router.delete("/conversations/{conversation_id}")
async def delete_conversation_endpoint(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
):
    deleted = await delete_conversation(db, conversation_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"message": "Conversation deleted successfully."}
