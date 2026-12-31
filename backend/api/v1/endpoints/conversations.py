import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.v1.dependencies import get_current_user
from backend.models import User
from backend.services.conversations import (
    clear_conversations,
    delete_conversation,
    get_conversation,
    list_conversations,
)
from backend.db.session import get_db

router = APIRouter(prefix="/api/v1")
logger = logging.getLogger(__name__)


@router.get("/conversations")
async def list_conversations_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return {"conversations": await list_conversations(db, user.id)}


@router.get("/conversations/{conversation_id}")
async def get_conversation_endpoint(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    conversation = await get_conversation(db, user.id, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return conversation


@router.delete("/conversations")
async def clear_conversations_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        deleted_count = await clear_conversations(db, user.id)
    except Exception as exc:
        logger.exception("Failed to clear conversations")
        raise HTTPException(
            status_code=503,
            detail="Unable to clear conversations.",
        ) from exc
    return {
        "message": "All conversations cleared successfully.",
        "deleted_count": deleted_count,
    }


@router.delete("/conversations/{conversation_id}")
async def delete_conversation_endpoint(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    deleted = await delete_conversation(db, user.id, conversation_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"message": "Conversation deleted successfully."}
