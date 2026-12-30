from fastapi import APIRouter, HTTPException

from backend.ai.orchestration import agent as agent_orchestration
from backend.schemas import AgentGoalRequest


router = APIRouter(prefix="/api/v1/agent", tags=["Agent Mode"])


@router.post("/plans")
async def create_plan(request: AgentGoalRequest):
    try:
        return await agent_orchestration.create_plan(request.goal)
    except agent_orchestration.PlanGenerationError as exc:
        raise HTTPException(
            502,
            "Could not generate a valid plan. Please try a clearer goal.",
        ) from exc


@router.get("/plans/{plan_id}")
async def get_plan(plan_id: str):
    try:
        return agent_orchestration.get_plan(plan_id)
    except agent_orchestration.PlanNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.post("/plans/{plan_id}/steps/{step_index}/run")
async def run_step(plan_id: str, step_index: int):
    try:
        return await agent_orchestration.run_step(plan_id, step_index)
    except (
        agent_orchestration.PlanNotFoundError,
        agent_orchestration.StepNotFoundError,
    ) as exc:
        raise HTTPException(404, str(exc)) from exc
    except (
        agent_orchestration.EarlierStepsIncompleteError,
        agent_orchestration.StepAlreadyRunningError,
    ) as exc:
        raise HTTPException(409, str(exc)) from exc
