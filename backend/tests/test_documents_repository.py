import unittest
from unittest.mock import AsyncMock, Mock

from sqlalchemy.dialects import postgresql

from backend.repositories import documents


class DocumentsRepositoryTests(unittest.IsolatedAsyncioTestCase):
    async def test_get_document_query_is_scoped_to_user(self):
        result = Mock()
        result.scalar_one_or_none.return_value = None
        db = Mock(execute=AsyncMock(return_value=result))

        document = await documents.get_document(
            db,
            "user-1",
            "document-1",
        )

        self.assertIsNone(document)
        statement = db.execute.await_args.args[0]
        compiled = statement.compile(dialect=postgresql.dialect())
        self.assertIn("documents.user_id =", str(compiled))
        self.assertIn("user-1", compiled.params.values())

    async def test_list_query_is_scoped_to_requested_user(self):
        result = Mock()
        result.all.return_value = []
        db = Mock(execute=AsyncMock(return_value=result))

        items = await documents.list_documents(db, "user-2")

        self.assertEqual(items, [])
        statement = db.execute.await_args.args[0]
        compiled = statement.compile(dialect=postgresql.dialect())
        self.assertIn("documents.user_id =", str(compiled))
        self.assertIn("user-2", compiled.params.values())

    async def test_empty_document_scope_skips_database_query(self):
        db = Mock(execute=AsyncMock())

        chunks = await documents.search_relevant_chunks(
            db,
            "user-1",
            [],
            [0.0] * 768,
            4,
        )

        self.assertEqual(chunks, [])
        db.execute.assert_not_awaited()

    async def test_search_scopes_cosine_search_and_applies_limit(self):
        result = Mock()
        result.scalars.return_value.all.return_value = []
        db = Mock(execute=AsyncMock(return_value=result))

        chunks = await documents.search_relevant_chunks(
            db,
            "user-1",
            ["selected-document"],
            [0.0] * 768,
            4,
        )

        self.assertEqual(chunks, [])
        statement = db.execute.await_args.args[0]
        compiled = statement.compile(dialect=postgresql.dialect())
        sql = str(compiled)
        self.assertIn("documents.id IN", sql)
        self.assertIn("documents.user_id =", sql)
        self.assertIn("document_chunks.embedding <=>", sql)
        self.assertIn("LIMIT", sql)
        self.assertIn(4, compiled.params.values())

    async def test_rag_query_requires_both_selected_ids_and_user_ownership(self):
        result = Mock()
        result.scalars.return_value.all.return_value = []
        db = Mock(execute=AsyncMock(return_value=result))
        selected_ids = ["owned-document", "other-users-document"]

        await documents.search_relevant_chunks(
            db,
            "user-1",
            selected_ids,
            [0.0] * 768,
            5,
        )

        compiled = db.execute.await_args.args[0].compile(
            dialect=postgresql.dialect(),
        )
        self.assertIn("documents.user_id =", str(compiled))
        self.assertIn("documents.id IN", str(compiled))
        self.assertIn("user-1", compiled.params.values())
        self.assertIn(selected_ids, compiled.params.values())


if __name__ == "__main__":
    unittest.main()
