from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models import Conversation, Message


async def load_history(
    db: AsyncSession,
    conversation_id: str,
) -> list[dict[str, str]]:
    result = await db.execute(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at, Message.id)
    )
    return [
        {"role": item.role, "content": item.content}
        for item in result.scalars().all()
    ]


async def list_conversations(db: AsyncSession) -> list[Conversation]:
    result = await db.execute(
        select(Conversation).order_by(Conversation.created_at.desc())
    )
    return list(result.scalars().all())


async def get_conversation(
    db: AsyncSession,
    conversation_id: str,
) -> Optional[Conversation]:
    return await db.get(Conversation, conversation_id)


async def delete_conversation(
    db: AsyncSession,
    conversation: Conversation,
) -> None:
    await db.delete(conversation)
    await db.commit()


async def delete_all_conversations(db: AsyncSession) -> int:
    try:
        result = await db.execute(select(Conversation))
        conversations = result.scalars().all()
        for conversation in conversations:
            await db.delete(conversation)
        await db.commit()
        return len(conversations)
    except Exception:
        await db.rollback()
        raise


async def save_exchange(
    db: AsyncSession,
    conversation_id: str,
    user_message: str,
    assistant_message: str,
) -> None:
    try:
        conversation = await db.get(Conversation, conversation_id)
        if conversation is None:
            conversation = Conversation(
                id=conversation_id,
                title=user_message[:40] or "New chat",
            )
            db.add(conversation)

        db.add_all([
            Message(
                conversation_id=conversation_id,
                role="user",
                content=user_message,
            ),
            Message(
                conversation_id=conversation_id,
                role="assistant",
                content=assistant_message,
            ),
        ])
        await db.commit()
    except Exception:
        await db.rollback()
        raise
