import unittest
from unittest.mock import AsyncMock, patch

from backend.services.chat import (
    _document_context,
    generate_chat_reply,
    stream_chat_reply,
)


class ChatServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_no_selected_documents_skips_embedding_and_repository_search(self):
        with (
            patch("backend.services.chat.embed_query") as embed_query,
            patch(
                "backend.services.chat.documents.search_relevant_chunks",
                new=AsyncMock(),
            ) as search_relevant_chunks,
        ):
            chunks = await _document_context(
                object(),
                "user-1",
                "question",
                [],
            )

        self.assertEqual(chunks, ("", ""))
        embed_query.assert_not_called()
        search_relevant_chunks.assert_not_awaited()

    async def test_generate_reply_uses_recent_history_and_persists_exchange(self):
        history = [
            {"role": "user", "content": str(index)}
            for index in range(12)
        ]
        db = object()
        with (
            patch(
                "backend.services.chat.conversations.load_history",
                new=AsyncMock(return_value=history),
            ),
            patch(
                "backend.services.chat.generate_response",
                return_value="answer",
            ) as generate_response,
            patch(
                "backend.services.chat.conversations.save_exchange",
                new=AsyncMock(),
            ) as save_exchange,
        ):
            answer = await generate_chat_reply(
                db,
                "user-1",
                "conversation-1",
                "question",
            )

        self.assertEqual(answer, "answer")
        self.assertEqual(
            generate_response.call_args.kwargs["history"],
            history[-10:],
        )
        save_exchange.assert_awaited_once_with(
            db,
            "user-1",
            "conversation-1",
            "question",
            "answer",
        )

    async def test_stream_persists_only_after_all_chunks_are_consumed(self):
        db = object()
        save_exchange = AsyncMock()
        with (
            patch(
                "backend.services.chat.stream_response",
                return_value=iter(["first", " second"]),
            ),
            patch(
                "backend.services.chat.conversations.save_exchange",
                new=save_exchange,
            ),
        ):
            chunks = [
                chunk async for chunk in stream_chat_reply(
                    db,
                    "user-1",
                    "conversation-2",
                    "question",
                    [],
                )
            ]

        self.assertEqual(chunks, ["first", " second"])
        save_exchange.assert_awaited_once_with(
            db,
            "user-1",
            "conversation-2",
            "question",
            "first second",
        )
