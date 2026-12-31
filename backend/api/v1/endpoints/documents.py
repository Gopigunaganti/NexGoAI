import logging

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.v1.dependencies import get_current_user
from backend.db.session import get_db
from backend.models import User
from backend.services.documents import (
    DocumentEmbeddingError,
    DocumentStorageError,
    create_document,
    delete_document,
    list_documents,
)
from backend.pdf_processing import (
    MAX_PDF_SIZE_BYTES,
    PDFProcessingError,
    PDFTooLargeError,
)

router = APIRouter(prefix="/api/v1")
logger = logging.getLogger(__name__)


@router.get("/documents")
async def list_documents_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        return {"documents": await list_documents(db, user.id)}
    except Exception as exc:
        logger.exception("Failed to list documents")
        raise HTTPException(
            status_code=503,
            detail="Unable to load documents.",
        ) from exc


@router.post("/documents", status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        content = await file.read(MAX_PDF_SIZE_BYTES + 1)
        try:
            return await create_document(
                db,
                user.id,
                file.filename or "",
                file.content_type,
                content,
            )
        except PDFProcessingError as exc:
            status_code = 413 if isinstance(exc, PDFTooLargeError) else 400
            raise HTTPException(
                status_code=status_code,
                detail=str(exc),
            ) from exc
        except DocumentEmbeddingError as exc:
            logger.exception("PDF embedding generation failed")
            raise HTTPException(
                status_code=503,
                detail="PDF indexing is unavailable.",
            ) from exc
        except DocumentStorageError as exc:
            logger.exception("PDF document storage failed")
            raise HTTPException(
                status_code=503,
                detail="The document could not be saved.",
            ) from exc
    finally:
        await file.close()


@router.delete("/documents/{document_id}")
async def delete_document_endpoint(
    document_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        deleted = await delete_document(db, user.id, document_id)
    except DocumentStorageError as exc:
        logger.exception("PDF document deletion failed")
        raise HTTPException(
            status_code=503,
            detail="The document could not be deleted.",
        ) from exc
    if not deleted:
        raise HTTPException(status_code=404, detail="Document not found.")
    return {"message": "Document deleted successfully."}
