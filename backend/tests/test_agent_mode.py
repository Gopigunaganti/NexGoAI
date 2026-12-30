import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.agent_mode import _safe_calc
from backend.main import app


class FakeChatModel:
    def __init__(self, response_content):
        self.response_content = response_content

    def invoke(self, _messages):
        return SimpleNamespace(content=self.response_content)


class AgentModeTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_safe_calculator_supports_basic_arithmetic(self):
        self.assertEqual(_safe_calc("(1200 * 12) / 4"), "3600.0")
        self.assertEqual(_safe_calc("2 ** 3 + 1"), "9")

    def test_safe_calculator_rejects_python_execution(self):
        expressions = (
            "__import__('os').system('echo unsafe')",
            "open('/tmp/unsafe', 'w')",
            "x + 1",
        )
        for expression in expressions:
            with self.subTest(expression=expression):
                with self.assertRaises((ValueError, SyntaxError)):
                    _safe_calc(expression)

    def test_plan_creation_and_user_approved_step_execution(self):
        planned_response = SimpleNamespace(
            content=json.dumps({
                "steps": [{
                    "title": "Calculate savings",
                    "instruction": "(1200 * 12) / 4",
                    "tool": "calculate",
                }]
            })
        )

        with patch(
            "backend.agent_mode.model",
            FakeChatModel(planned_response.content),
        ):
            create_response = self.client.post(
                "/api/v1/agent/plans",
                json={"goal": "Calculate my savings target"},
            )

        self.assertEqual(create_response.status_code, 200)
        plan = create_response.json()
        self.assertEqual(len(plan["steps"]), 1)
        self.assertEqual(plan["steps"][0]["status"], "pending")

        run_response = self.client.post(
            f"/api/v1/agent/plans/{plan['plan_id']}/steps/0/run"
        )

        self.assertEqual(run_response.status_code, 200)
        completed_plan = run_response.json()
        self.assertEqual(completed_plan["steps"][0]["status"], "completed")
        self.assertEqual(completed_plan["steps"][0]["result"], "3600.0")

    def test_agent_rejects_running_a_later_step_first(self):
        planned_response = SimpleNamespace(
            content=json.dumps({
                "steps": [
                    {
                        "title": "First step",
                        "instruction": "2 + 2",
                        "tool": "calculate",
                    },
                    {
                        "title": "Second step",
                        "instruction": "3 + 3",
                        "tool": "calculate",
                    },
                ]
            })
        )

        with patch(
            "backend.agent_mode.model",
            FakeChatModel(planned_response.content),
        ):
            create_response = self.client.post(
                "/api/v1/agent/plans",
                json={"goal": "Calculate two values sequentially"},
            )

        plan_id = create_response.json()["plan_id"]
        response = self.client.post(
            f"/api/v1/agent/plans/{plan_id}/steps/1/run"
        )

        self.assertEqual(response.status_code, 409)


if __name__ == "__main__":
    unittest.main()
