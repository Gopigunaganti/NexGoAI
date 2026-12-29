from backend.models import Base
from backend.core.config import get_settings
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import text

settings = get_settings()

engine = create_async_engine(
    settings.database_url.get_secret_value(),
    echo=False,
    pool_pre_ping=True,
)

async def create_tables():
    async with engine.begin() as connection:
        await connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await connection.run_sync(Base.metadata.create_all)
async def test_database_connection():
    async with engine.connect() as connection:
        result = await connection.execute(text("SELECT version()"))
        return result.scalar()
