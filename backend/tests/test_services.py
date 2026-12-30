import unittest

from backend.services import MAX_PROMPT_CHARACTERS, _prepare_inputs


class ServicePromptTests(unittest.TestCase):
    def test_prompt_budget_keeps_question_context_and_most_recent_history(self):
        message = "q" * 4000
        context = "c" * 4000
        history = [
            {"role": "user", "content": "old " * 500},
            {"role": "assistant", "content": "recent " * 500},
        ]

        inputs = _prepare_inputs(message, history, context)

        history_length = sum(len(item.content) for item in inputs["history"])
        context_length = len(inputs["context"].removeprefix("Document context:\n"))
        self.assertLessEqual(
            len(inputs["message"]) + context_length + history_length,
            MAX_PROMPT_CHARACTERS,
        )
        self.assertEqual(len(inputs["history"]), 1)
        self.assertEqual(
            inputs["history"][0].content,
            history[-1]["content"][-1000:],
        )


if __name__ == "__main__":
    unittest.main()
