import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fastapi import HTTPException

from backend.ai.orchestration import agent
from backend.api.v1.endpoints import agent as agent_endpoint
from backend.schemas import AgentGoalRequest


class AgentModeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        agent.PLANS.clear()

    def tearDown(self):
        agent.PLANS.clear()

    async def test_create_plan_validates_and_stores_generated_steps(self):
        response = SimpleNamespace(content=json.dumps({
            "steps": [{
                "title": "Calculate",
                "instruction": "2 + 2",
                "tool": "calculate",
            }],
        }))
        fake_model = SimpleNamespace(invoke=Mock(return_value=response))
        with patch.object(agent, "model", fake_model):
            plan = await agent.create_plan("Calculate two plus two")

        self.assertEqual(plan["goal"], "Calculate two plus two")
        self.assertEqual(plan["steps"][0]["status"], "pending")
        self.assertIn(plan["plan_id"], agent.PLANS)

    async def test_calculation_step_completes_and_persists_result(self):
        agent.PLANS["plan-1"] = {
            "goal": "Calculate",
            "steps": [{
                "title": "Add",
                "instruction": "2 + 2",
                "tool": "calculate",
                "status": "pending",
                "result": None,
            }],
        }

        plan = await agent.run_step("plan-1", 0)

        self.assertEqual(plan["steps"][0]["status"], "completed")
        self.assertEqual(plan["steps"][0]["result"], "4")

    async def test_endpoint_maps_plan_generation_failure_to_existing_status(self):
        with (
            patch.object(
                agent_endpoint.agent_orchestration,
                "create_plan",
                side_effect=agent.PlanGenerationError(),
            ),
            self.assertRaises(HTTPException) as error,
        ):
            await agent_endpoint.create_plan(
                AgentGoalRequest(goal="Create a plan")
            )

        self.assertEqual(error.exception.status_code, 502)

    async def test_endpoint_maps_incomplete_prior_step_to_conflict(self):
        agent.PLANS["plan-2"] = {
            "goal": "Calculate",
            "steps": [
                {
                    "title": "First",
                    "instruction": "1 + 1",
                    "tool": "calculate",
                    "status": "pending",
                    "result": None,
                },
                {
                    "title": "Second",
                    "instruction": "2 + 2",
                    "tool": "calculate",
                    "status": "pending",
                    "result": None,
                },
            ],
        }

        with self.assertRaises(HTTPException) as error:
            await agent_endpoint.run_step("plan-2", 1)

        self.assertEqual(error.exception.status_code, 409)
        self.assertEqual(error.exception.detail, "Complete earlier steps first.")

    async def test_endpoint_maps_missing_plan_to_not_found(self):
        with self.assertRaises(HTTPException) as error:
            await agent_endpoint.get_plan("missing-plan")

        self.assertEqual(error.exception.status_code, 404)
        self.assertEqual(
            error.exception.detail,
            "Plan not found (plans reset when the server restarts).",
        )
