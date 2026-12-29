from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from backend.conversation_service import (
    delete_conversation,
    get_conversation,
    list_conversations,
)
from backend.db_session import get_db

router = APIRouter(prefix="/api/v1")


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


@router.delete("/conversations/{conversation_id}")
async def delete_conversation_endpoint(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
):
    deleted = await delete_conversation(db, conversation_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"message": "Conversation deleted successfully."}
