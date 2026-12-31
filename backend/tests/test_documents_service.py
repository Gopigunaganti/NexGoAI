import unittest
from unittest.mock import AsyncMock, patch

from backend.pdf_processing import PDFChunk
from backend.services.documents import create_document


class DocumentServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_create_document_embeds_and_persists_extracted_chunks(self):
        db = object()
        chunks = [
            PDFChunk(page_number=1, content="First chunk"),
            PDFChunk(page_number=2, content="Second chunk"),
        ]
        vectors = [[0.1] * 768, [0.2] * 768]
        with (
            patch(
                "backend.services.documents.validate_pdf_upload",
                return_value="guide.pdf",
            ),
            patch(
                "backend.services.documents.extract_pdf_chunks",
                return_value=chunks,
            ),
            patch(
                "backend.services.documents.asyncio.to_thread",
                new=AsyncMock(return_value=vectors),
            ) as embed_documents,
            patch(
                "backend.services.documents.documents.save_document",
                new=AsyncMock(),
            ) as save_document,
        ):
            result = await create_document(
                db,
                "user-1",
                "guide.pdf",
                "application/pdf",
                b"%PDF-1.7 data",
            )

        self.assertEqual(result["filename"], "guide.pdf")
        self.assertEqual(result["chunk_count"], 2)
        document = save_document.await_args.args[1]
        self.assertEqual(document.user_id, "user-1")
        self.assertEqual(
            [
                (chunk.page_number, chunk.content, chunk.embedding)
                for chunk in document.chunks
            ],
            [
                (1, "First chunk", vectors[0]),
                (2, "Second chunk", vectors[1]),
            ],
        )
        embed_documents.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
