from fastapi import APIRouter, Depends

from backend.api.v1.dependencies import require_allowed_origin
from backend.api.v1.endpoints import auth, chat, conversations, documents, health

router = APIRouter(dependencies=[Depends(require_allowed_origin)])
router.include_router(health.router)
router.include_router(auth.router)
router.include_router(chat.router)
router.include_router(conversations.router)
router.include_router(documents.router)
