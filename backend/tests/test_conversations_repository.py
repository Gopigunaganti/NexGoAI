import unittest
from unittest.mock import AsyncMock, Mock, patch

from backend.models import Conversation, Message
from backend.repositories import conversations


class FakeResult:
    def __init__(self, rows):
        self.rows = rows

    def scalars(self):
        return self

    def all(self):
        return self.rows


class FakeSessionContext:
    def __init__(self):
        self.get = AsyncMock(return_value=None)
        self.add = Mock()
        self.add_all = Mock()
        self.commit = AsyncMock()

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        return False


class ConversationsRepositoryTests(unittest.IsolatedAsyncioTestCase):
    async def test_load_history_maps_messages_to_existing_contract(self):
        rows = [
            Message(role="user", content="hello"),
            Message(role="assistant", content="hi"),
        ]
        db = Mock()
        db.execute = AsyncMock(return_value=FakeResult(rows))

        history = await conversations.load_history(db, "conversation-1")

        self.assertEqual(
            history,
            [
                {"role": "user", "content": "hello"},
                {"role": "assistant", "content": "hi"},
            ],
        )

    async def test_save_exchange_creates_conversation_and_commits_messages(self):
        session = FakeSessionContext()
        with patch(
            "backend.repositories.conversations.AsyncSessionLocal",
            return_value=session,
        ):
            await conversations.save_exchange(
                "conversation-2",
                "a long enough title",
                "answer",
            )

        created_conversation = session.add.call_args.args[0]
        self.assertIsInstance(created_conversation, Conversation)
        self.assertEqual(created_conversation.title, "a long enough title")
        messages = session.add_all.call_args.args[0]
        self.assertEqual(
            [(message.role, message.content) for message in messages],
            [("user", "a long enough title"), ("assistant", "answer")],
        )
        session.commit.assert_awaited_once()
