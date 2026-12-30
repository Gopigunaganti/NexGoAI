from types import SimpleNamespace
import unittest

from backend.ai.retrieval import (
    format_context,
    format_source_citations,
)
from backend.schemas import ChatRequest


class RetrievalTests(unittest.TestCase):
    def test_chat_request_defaults_to_plain_chat_and_limits_document_scope(self):
        request = ChatRequest(message="Hello")
        self.assertEqual(request.document_ids, [])

        with self.assertRaises(ValueError):
            ChatRequest(message="Hello", document_ids=["doc"] * 21)

    def test_context_and_citations_include_document_pages_once(self):
        first = SimpleNamespace(
            document=SimpleNamespace(filename="guide.pdf"),
            page_number=2,
            content="Relevant excerpt",
        )
        repeated_source = SimpleNamespace(
            document=SimpleNamespace(filename="guide.pdf"),
            page_number=2,
            content="Another excerpt",
        )

        self.assertIn("[guide.pdf, p. 2]", format_context([first]))
        self.assertEqual(
            format_source_citations([first, repeated_source]),
            "\n\nSources: guide.pdf (p. 2)",
        )


if __name__ == "__main__":
    unittest.main()
