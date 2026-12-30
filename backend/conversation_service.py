from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from backend.models import Conversation
from backend.repositories import conversations


async def list_conversations(db: AsyncSession) -> list[dict]:
    items = await conversations.list_conversations(db)
    result = []
    for item in items:
        result.append({
            "conversation_id": item.id,
            "title": item.title,
            "messages": await conversations.load_history(db, item.id),
        })
    return result


async def get_conversation(
    db: AsyncSession,
    conversation_id: str,
) -> Optional[dict]:
    item = await conversations.get_conversation(db, conversation_id)
    if item is None:
        return None
    return {
        "conversation_id": conversation_id,
        "messages": await conversations.load_history(db, conversation_id),
    }


async def delete_conversation(
    db: AsyncSession,
    conversation_id: str,
) -> bool:
    item = await conversations.get_conversation(db, conversation_id)
    if item is None:
        return False
    await conversations.delete_conversation(db, item)
    return True


async def clear_conversations(db: AsyncSession) -> int:
    return await conversations.delete_all_conversations(db)
