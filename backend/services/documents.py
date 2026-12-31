import asyncio
from typing import Optional
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from backend.ai.embeddings import embed_documents
from backend.models import Document, DocumentChunk
from backend.pdf_processing import (
    PDFProcessingError,
    extract_pdf_chunks,
    validate_pdf_upload,
)
from backend.repositories import documents


class DocumentEmbeddingError(RuntimeError):
    pass


class DocumentStorageError(RuntimeError):
    pass


async def list_documents(db: AsyncSession, user_id: str) -> list[dict]:
    return await documents.list_documents(db, user_id)


async def create_document(
    db: AsyncSession,
    user_id: str,
    filename: str,
    content_type: Optional[str],
    content: bytes,
) -> dict:
    safe_filename = validate_pdf_upload(filename, content_type, content)
    chunks = extract_pdf_chunks(content)

    try:
        vectors = await asyncio.to_thread(
            embed_documents,
            [chunk.content for chunk in chunks],
        )
        if len(vectors) != len(chunks):
            raise ValueError("The embedding service returned an incomplete batch.")
    except Exception as exc:
        raise DocumentEmbeddingError from exc

    document = Document(
        id=str(uuid4()),
        filename=safe_filename,
        user_id=user_id,
    )
    document.chunks = [
        DocumentChunk(
            page_number=chunk.page_number,
            content=chunk.content,
            embedding=vector,
        )
        for chunk, vector in zip(chunks, vectors)
    ]

    try:
        await documents.save_document(db, document)
    except Exception as exc:
        raise DocumentStorageError from exc

    return {
        "id": document.id,
        "filename": document.filename,
        "chunk_count": len(chunks),
    }


async def delete_document(
    db: AsyncSession,
    user_id: str,
    document_id: str,
) -> bool:
    try:
        document = await documents.get_document(db, user_id, document_id)
        if document is None:
            return False
        await documents.delete_document(db, document)
    except Exception as exc:
        raise DocumentStorageError from exc
    return True
