import asyncio
import logging
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db_session import get_db
from backend.embeddings import EMBEDDING_MODEL, embed_documents
from backend.models import Document, DocumentChunk
from backend.pdf_processing import (
    MAX_PDF_SIZE_BYTES,
    PDFProcessingError,
    PDFTooLargeError,
    extract_pdf_chunks,
    validate_pdf_upload,
)

router = APIRouter(prefix="/api/v1")
logger = logging.getLogger(__name__)


@router.get("/documents")
async def list_documents(db: AsyncSession = Depends(get_db)):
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
    return {
        "documents": [
            {
                "id": row.id,
                "filename": row.filename,
                "created_at": row.created_at,
                "chunk_count": row.chunk_count,
            }
            for row in result.all()
        ]
    }


@router.post("/documents", status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    try:
        content = await file.read(MAX_PDF_SIZE_BYTES + 1)
        filename = validate_pdf_upload(
            file.filename or "",
            file.content_type,
            content,
        )
        chunks = extract_pdf_chunks(content)
    except PDFProcessingError as exc:
        status_code = 413 if isinstance(exc, PDFTooLargeError) else 400
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc
    finally:
        await file.close()

    try:
        vectors = await asyncio.to_thread(
            embed_documents,
            [chunk.content for chunk in chunks],
        )
        if len(vectors) != len(chunks):
            raise ValueError("The embedding service returned an incomplete batch.")
    except Exception as exc:
        logger.exception("PDF embedding generation failed.")
        raise HTTPException(
            status_code=503,
            detail=(
                "PDF indexing is unavailable. Check that the local "
                f"{EMBEDDING_MODEL} embedding model can be loaded. On first "
                "use, the model may need to be downloaded."
            ),
        ) from exc

    document = Document(id=str(uuid4()), filename=filename)
    document.chunks = [
        DocumentChunk(
            page_number=chunk.page_number,
            content=chunk.content,
            embedding=vector,
        )
        for chunk, vector in zip(chunks, vectors)
    ]
    db.add(document)

    try:
        await db.commit()
    except Exception as exc:
        await db.rollback()
        logger.exception("PDF document storage failed.")
        raise HTTPException(
            status_code=503,
            detail="The document could not be saved to the vector database.",
        ) from exc

    return {
        "id": document.id,
        "filename": document.filename,
        "chunk_count": len(chunks),
    }


@router.delete("/documents/{document_id}")
async def delete_document(
    document_id: str,
    db: AsyncSession = Depends(get_db),
):
    document = await db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")

    try:
        await db.delete(document)
        await db.commit()
    except Exception as exc:
        await db.rollback()
        logger.exception("PDF document deletion failed.")
        raise HTTPException(
            status_code=503,
            detail="The document could not be deleted.",
        ) from exc

    return {"message": "Document deleted successfully."}
