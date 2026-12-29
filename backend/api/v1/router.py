from fastapi import APIRouter

from backend.agent_mode import router as agent_router
from backend.api.v1.endpoints import chat, conversations, documents, health

router = APIRouter()
router.include_router(health.router)
router.include_router(agent_router)
router.include_router(chat.router)
router.include_router(conversations.router)
router.include_router(documents.router)
