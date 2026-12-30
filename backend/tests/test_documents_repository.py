import unittest
from unittest.mock import AsyncMock, Mock

from sqlalchemy.dialects import postgresql

from backend.repositories import documents


class DocumentsRepositoryTests(unittest.IsolatedAsyncioTestCase):
    async def test_empty_document_scope_skips_database_query(self):
        db = Mock(execute=AsyncMock())

        chunks = await documents.search_relevant_chunks(db, [], [0.0] * 768, 4)

        self.assertEqual(chunks, [])
        db.execute.assert_not_awaited()

    async def test_search_scopes_cosine_search_and_applies_limit(self):
        result = Mock()
        result.scalars.return_value.all.return_value = []
        db = Mock(execute=AsyncMock(return_value=result))

        chunks = await documents.search_relevant_chunks(
            db,
            ["selected-document"],
            [0.0] * 768,
            4,
        )

        self.assertEqual(chunks, [])
        statement = db.execute.await_args.args[0]
        compiled = statement.compile(dialect=postgresql.dialect())
        sql = str(compiled)
        self.assertIn("document_chunks.document_id IN", sql)
        self.assertIn("document_chunks.embedding <=>", sql)
        self.assertIn("LIMIT", sql)
        self.assertIn(4, compiled.params.values())


if __name__ == "__main__":
    unittest.main()
