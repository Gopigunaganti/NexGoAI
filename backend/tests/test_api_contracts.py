import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from backend.api.v1.dependencies import get_current_user
from backend.api.v1.endpoints import chat, conversations, documents
from backend.db.session import get_db
from backend.main import app


class APIContractTests(unittest.TestCase):
    def setUp(self):
        async def override_get_db():
            yield object()

        self.override_get_db = override_get_db
        app.dependency_overrides[get_db] = self.override_get_db
        app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
            id="user-1",
            email="user@example.test",
            is_active=True,
        )
        self.client = TestClient(
            app,
            headers={"Origin": "http://localhost:5173"},
        )
        self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None, None, None)
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_current_user, None)

    def test_existing_paths_and_methods_remain_available(self):
        response = self.client.get("/openapi.json")
        self.assertEqual(response.status_code, 200)

        paths = response.json()["paths"]
        expected = {
            "/health": {"get"},
            "/api/v1/auth/register": {"post"},
            "/api/v1/auth/login": {"post"},
            "/api/v1/auth/logout": {"post"},
            "/api/v1/auth/me": {"get"},
            "/api/v1/chat": {"post"},
            "/api/v1/chat/stream": {"post"},
            "/api/v1/conversations": {"get", "delete"},
            "/api/v1/conversations/{conversation_id}": {"get", "delete"},
            "/api/v1/documents": {"get", "post"},
            "/api/v1/documents/{document_id}": {"delete"},
        }
        actual = {
            path: set(operations)
            for path, operations in paths.items()
            if path in expected
        }
        self.assertEqual(actual, expected)

    def test_agent_mode_routes_remain_unmounted(self):
        response = self.client.get("/openapi.json")

        self.assertEqual(response.status_code, 200)
        self.assertFalse(any(
            path.startswith("/api/v1/agent")
            for path in response.json()["paths"]
        ))

    def test_health_response_contract(self):
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "healthy"})

    def test_chat_request_and_response_contract(self):
        with patch.object(
            chat,
            "generate_chat_reply",
            new=AsyncMock(return_value="reply"),
        ) as generate_chat_reply, patch.object(
            chat,
            "conversation_exists",
            new=AsyncMock(return_value=True),
        ):
            response = self.client.post(
                "/api/v1/chat",
                json={
                    "message": "  hello  ",
                    "conversation_id": "conversation-1",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            set(response.json()),
            {"conversation_id", "message", "model"},
        )
        self.assertEqual(response.json()["conversation_id"], "conversation-1")
        self.assertEqual(response.json()["message"], "reply")
        generate_chat_reply.assert_awaited_once()
        self.assertEqual(generate_chat_reply.await_args.args[1:], (
            "user-1",
            "conversation-1",
            "hello",
            [],
        ))

    def test_chat_accepts_document_ids(self):
        with patch.object(
            chat,
            "generate_chat_reply",
            new=AsyncMock(return_value="reply"),
        ) as generate_chat_reply, patch.object(
            chat,
            "conversation_exists",
            new=AsyncMock(return_value=True),
        ):
            response = self.client.post(
                "/api/v1/chat",
                json={
                    "message": "summarize this",
                    "conversation_id": "conversation-1",
                    "document_ids": ["document-1"],
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(generate_chat_reply.await_args.args[1:], (
            "user-1",
            "conversation-1",
            "summarize this",
            ["document-1"],
        ))

    def test_chat_rejects_unowned_conversation_id(self):
        with (
            patch.object(
                chat,
                "conversation_exists",
                new=AsyncMock(return_value=False),
            ),
            patch.object(
                chat,
                "generate_chat_reply",
                new=AsyncMock(return_value="must not run"),
            ) as generate_chat_reply,
        ):
            response = self.client.post(
                "/api/v1/chat",
                json={
                    "message": "hello",
                    "conversation_id": "another-users-conversation",
                },
            )

        self.assertEqual(response.status_code, 404)
        generate_chat_reply.assert_not_awaited()

    def test_document_library_contracts(self):
        expected = [{
            "id": "document-1",
            "filename": "guide.pdf",
            "chunk_count": 3,
        }]
        with patch.object(
            documents,
            "list_documents",
            new=AsyncMock(return_value=expected),
        ):
            response = self.client.get("/api/v1/documents")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"documents": expected})

        with patch.object(
            documents,
            "delete_document",
            new=AsyncMock(return_value=True),
        ):
            response = self.client.delete("/api/v1/documents/document-1")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"message": "Document deleted successfully."},
        )

    def test_document_upload_contract(self):
        uploaded = {
            "id": "document-1",
            "filename": "guide.pdf",
            "chunk_count": 3,
        }
        with patch.object(
            documents,
            "create_document",
            new=AsyncMock(return_value=uploaded),
        ) as create_document:
            response = self.client.post(
                "/api/v1/documents",
                files={
                    "file": (
                        "guide.pdf",
                        b"%PDF-1.7 placeholder",
                        "application/pdf",
                    )
                },
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json(), uploaded)
        self.assertEqual(create_document.await_args.args[1:], (
            "user-1",
            "guide.pdf",
            "application/pdf",
            b"%PDF-1.7 placeholder",
        ))

    def test_streaming_event_contract(self):
        async def fake_stream(*args):
            yield "hello"
            yield " world"

        with (
            patch.object(
                chat,
                "conversation_exists",
                new=AsyncMock(return_value=True),
            ),
            patch.object(
                chat,
                "load_recent_history",
                new=AsyncMock(return_value=[]),
            ),
            patch.object(chat, "stream_chat_reply", side_effect=fake_stream),
        ):
            response = self.client.post(
                "/api/v1/chat/stream",
                json={"message": "hello", "conversation_id": "conversation-2"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.headers["content-type"].startswith("text/event-stream"))
        self.assertIn('event: conversation_id\ndata: {"conversation_id": "conversation-2"}', response.text)
        self.assertIn('event: token\ndata: {"text": "hello"}', response.text)
        self.assertIn('event: token\ndata: {"text": " world"}', response.text)
        self.assertIn('event: done\ndata: {"conversation_id": "conversation-2"', response.text)

    def test_stream_persists_before_request_session_is_closed(self):
        events = []

        class TrackingSession:
            closed = False

        db = TrackingSession()

        async def override_get_db():
            try:
                yield db
            finally:
                db.closed = True
                events.append("closed")

        async def save_exchange(session, *args):
            self.assertIs(session, db)
            self.assertFalse(session.closed)
            events.append("saved")

        app.dependency_overrides[get_db] = override_get_db
        with (
            patch.object(
                chat,
                "load_recent_history",
                new=AsyncMock(return_value=[]),
            ),
            patch(
                "backend.services.chat.stream_response",
                return_value=iter(["answer"]),
            ),
            patch.object(
                chat,
                "conversation_exists",
                new=AsyncMock(return_value=True),
            ),
            patch(
                "backend.services.chat.conversations.save_exchange",
                new=AsyncMock(side_effect=save_exchange),
            ),
        ):
            response = self.client.post(
                "/api/v1/chat/stream",
                json={"message": "hello", "conversation_id": "conversation-3"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn("event: done", response.text)
        self.assertEqual(events, ["saved", "closed"])

    def test_conversation_list_shape(self):
        expected = [{
            "conversation_id": "conversation-1",
            "title": "A chat",
            "messages": [{"role": "user", "content": "hello"}],
        }]
        with patch.object(
            conversations,
            "list_conversations",
            new=AsyncMock(return_value=expected),
        ):
            response = self.client.get("/api/v1/conversations")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"conversations": expected})

    def test_conversation_not_found_and_delete_contracts(self):
        with patch.object(
            conversations,
            "get_conversation",
            new=AsyncMock(return_value=None),
        ):
            response = self.client.get("/api/v1/conversations/missing")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json(), {"detail": "Conversation not found."})

        with patch.object(
            conversations,
            "delete_conversation",
            new=AsyncMock(return_value=True),
        ):
            response = self.client.delete("/api/v1/conversations/conversation-1")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"message": "Conversation deleted successfully."},
        )

    def test_clear_all_conversations_endpoint(self):
        with patch.object(
            conversations,
            "clear_conversations",
            new=AsyncMock(return_value=2),
        ):
            response = self.client.delete("/api/v1/conversations")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["deleted_count"], 2)

    def test_protected_routes_require_authentication(self):
        app.dependency_overrides.pop(get_current_user, None)

        protected_requests = [
            ("GET", "/api/v1/conversations", None),
            ("GET", "/api/v1/conversations/conversation-1", None),
            ("DELETE", "/api/v1/conversations", None),
            ("DELETE", "/api/v1/conversations/conversation-1", None),
            ("GET", "/api/v1/documents", None),
            ("GET", "/api/v1/auth/me", None),
            (
                "POST",
                "/api/v1/documents",
                {
                    "files": {
                        "file": (
                            "guide.pdf",
                            b"%PDF-1.7 placeholder",
                            "application/pdf",
                        )
                    }
                },
            ),
            ("DELETE", "/api/v1/documents/document-1", None),
            ("POST", "/api/v1/chat", {"json": {"message": "hello"}}),
            ("POST", "/api/v1/chat/stream", {"json": {"message": "hello"}}),
        ]
        for method, path, kwargs in protected_requests:
            with self.subTest(method=method, path=path):
                response = self.client.request(method, path, **(kwargs or {}))
                self.assertEqual(response.status_code, 401)

    def test_mutating_api_routes_reject_untrusted_origins(self):
        response = self.client.delete(
            "/api/v1/conversations",
            headers={"Origin": "https://attacker.example"},
        )

        self.assertEqual(response.status_code, 403)
