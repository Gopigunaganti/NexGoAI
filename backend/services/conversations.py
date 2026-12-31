from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from backend.repositories import conversations


async def list_conversations(db: AsyncSession, user_id: str) -> list[dict]:
    items = await conversations.list_conversations(db, user_id)
    result = []
    for item in items:
        result.append({
            "conversation_id": item.id,
            "title": item.title,
            "messages": await conversations.load_history(db, user_id, item.id),
        })
    return result


async def get_conversation(
    db: AsyncSession,
    user_id: str,
    conversation_id: str,
) -> Optional[dict]:
    item = await conversations.get_conversation(db, user_id, conversation_id)
    if item is None:
        return None
    return {
        "conversation_id": conversation_id,
        "messages": await conversations.load_history(db, user_id, conversation_id),
    }


async def delete_conversation(
    db: AsyncSession,
    user_id: str,
    conversation_id: str,
) -> bool:
    item = await conversations.get_conversation(db, user_id, conversation_id)
    if item is None:
        return False
    await conversations.delete_conversation(db, item)
    return True


async def clear_conversations(db: AsyncSession, user_id: str) -> int:
    return await conversations.delete_all_conversations(db, user_id)


async def conversation_exists(
    db: AsyncSession,
    user_id: str,
    conversation_id: str,
) -> bool:
    return (
        await conversations.get_conversation(db, user_id, conversation_id)
    ) is not None
