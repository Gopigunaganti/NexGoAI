from collections.abc import Sequence
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from backend.models import Document, DocumentChunk


async def search_relevant_chunks(
    db: AsyncSession,
    document_ids: Sequence[str],
    query_vector: list[float],
    limit: int,
) -> list[DocumentChunk]:
    if not document_ids:
        return []

    result = await db.execute(
        select(DocumentChunk)
        .options(joinedload(DocumentChunk.document))
        .where(DocumentChunk.document_id.in_(document_ids))
        .order_by(DocumentChunk.embedding.cosine_distance(query_vector))
        .limit(limit)
    )
    return list(result.scalars().all())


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
