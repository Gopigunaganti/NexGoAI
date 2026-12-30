from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models import Document, DocumentChunk


async def list_documents(db: AsyncSession) -> list[dict]:
    result = await db.execute(
        select(
            Document.id,
            Document.filename,
            Document.created_at,
            func.count(DocumentChunk.id).label("chunk_count"),
        )
        .outerjoin(DocumentChunk, DocumentChunk.document_id == Document.id)
        .group_by(Document.id)
        .order_by(Document.created_at.desc())
    )
    return [
        {
            "id": row.id,
            "filename": row.filename,
            "created_at": row.created_at,
            "chunk_count": row.chunk_count,
        }
        for row in result.all()
    ]


async def save_document(db: AsyncSession, document: Document) -> None:
    try:
        db.add(document)
        await db.commit()
    except Exception:
        await db.rollback()
        raise


async def get_document(
    db: AsyncSession,
    document_id: str,
) -> Optional[Document]:
    return await db.get(Document, document_id)


async def delete_document(db: AsyncSession, document: Document) -> None:
    try:
        await db.delete(document)
        await db.commit()
    except Exception:
        await db.rollback()
        raise
