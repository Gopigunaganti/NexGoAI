import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from backend.models import Conversation, Message
from backend.repositories import conversations
from sqlalchemy.dialects import postgresql


class FakeResult:
    def __init__(self, rows):
        self.rows = rows

    def scalars(self):
        return self

    def all(self):
        return self.rows

    def scalar_one_or_none(self):
        return self.rows[0] if self.rows else None


class FakeSession:
    def __init__(self):
        self.get = AsyncMock(return_value=None)
        self.add = Mock()
        self.add_all = Mock()
        self.commit = AsyncMock()
        self.rollback = AsyncMock()


class ConversationsRepositoryTests(unittest.IsolatedAsyncioTestCase):
    async def test_load_history_maps_messages_to_existing_contract(self):
        rows = [
            Message(role="user", content="hello"),
            Message(role="assistant", content="hi"),
        ]
        db = Mock()
        db.execute = AsyncMock(return_value=FakeResult(rows))

        history = await conversations.load_history(db, "user-1", "conversation-1")

        self.assertEqual(
            history,
            [
                {"role": "user", "content": "hello"},
                {"role": "assistant", "content": "hi"},
            ],
        )

    async def test_get_conversation_query_is_scoped_to_user(self):
        db = Mock(execute=AsyncMock(return_value=FakeResult([])))

        conversation = await conversations.get_conversation(
            db,
            "user-1",
            "conversation-1",
        )

        self.assertIsNone(conversation)
        statement = db.execute.await_args.args[0]
        compiled = statement.compile(dialect=postgresql.dialect())
        self.assertIn("conversations.user_id =", str(compiled))
        self.assertIn("user-1", compiled.params.values())

    async def test_history_query_joins_and_scopes_parent_conversation(self):
        db = Mock(execute=AsyncMock(return_value=FakeResult([])))

        history = await conversations.load_history(
            db,
            "user-1",
            "conversation-1",
        )

        self.assertEqual(history, [])
        statement = db.execute.await_args.args[0]
        compiled = statement.compile(dialect=postgresql.dialect())
        sql = str(compiled)
        self.assertIn("JOIN conversations", sql)
        self.assertIn("conversations.user_id =", sql)
        self.assertIn("user-1", compiled.params.values())

    async def test_list_query_is_scoped_to_requested_user(self):
        db = Mock(execute=AsyncMock(return_value=FakeResult([])))

        items = await conversations.list_conversations(db, "user-2")

        self.assertEqual(items, [])
        statement = db.execute.await_args.args[0]
        compiled = statement.compile(dialect=postgresql.dialect())
        self.assertIn("conversations.user_id =", str(compiled))
        self.assertIn("user-2", compiled.params.values())

    async def test_save_exchange_creates_conversation_and_commits_messages(self):
        session = FakeSession()
        await conversations.save_exchange(
            session,
            "user-1",
            "conversation-2",
            "a long enough title",
            "answer",
        )

        created_conversation = session.add.call_args.args[0]
        self.assertIsInstance(created_conversation, Conversation)
        self.assertEqual(created_conversation.title, "a long enough title")
        self.assertEqual(created_conversation.user_id, "user-1")
        messages = session.add_all.call_args.args[0]
        self.assertEqual(
            [(message.role, message.content) for message in messages],
            [("user", "a long enough title"), ("assistant", "answer")],
        )
        session.commit.assert_awaited_once()

    async def test_save_exchange_rolls_back_when_commit_fails(self):
        session = FakeSession()
        session.commit.side_effect = RuntimeError("commit failed")

        with self.assertRaisesRegex(RuntimeError, "commit failed"):
            await conversations.save_exchange(
                session,
                "user-1",
                "conversation-3",
                "question",
                "answer",
            )

        session.rollback.assert_awaited_once()

    async def test_save_exchange_refuses_conversation_owned_by_another_user(self):
        session = FakeSession()
        session.get.return_value = SimpleNamespace(user_id="user-2")

        with self.assertRaisesRegex(LookupError, "Conversation not found"):
            await conversations.save_exchange(
                session,
                "user-1",
                "conversation-4",
                "question",
                "answer",
            )

        session.add_all.assert_not_called()
        session.rollback.assert_awaited_once()
