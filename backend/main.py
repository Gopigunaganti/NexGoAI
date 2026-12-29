import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.v1.router import router
from backend.core.config import get_settings

settings = get_settings()
logging.basicConfig(level=getattr(logging, settings.log_level))

app = FastAPI(title="GenAI Knowledge Assistant")
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)
