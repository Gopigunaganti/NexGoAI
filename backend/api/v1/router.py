from fastapi import APIRouter

from backend.api.v1.endpoints import chat, conversations, documents, health

router = APIRouter()
router.include_router(health.router)
router.include_router(chat.router)
router.include_router(conversations.router)
router.include_router(documents.router)
