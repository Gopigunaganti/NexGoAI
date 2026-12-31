import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from backend.services.conversations import list_conversations


class ConversationServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_list_conversations_combines_metadata_and_history(self):
        db = object()
        item = SimpleNamespace(id="conversation-1", title="A chat")
        history = [{"role": "user", "content": "hello"}]

        with (
            patch(
                "backend.services.conversations.conversations.list_conversations",
                new=AsyncMock(return_value=[item]),
            ),
            patch(
                "backend.services.conversations.conversations.load_history",
                new=AsyncMock(return_value=history),
            ) as load_history,
        ):
            result = await list_conversations(db, "user-1")

        self.assertEqual(
            result,
            [{
                "conversation_id": "conversation-1",
                "title": "A chat",
                "messages": history,
            }],
        )
        load_history.assert_awaited_once_with(db, "user-1", "conversation-1")
