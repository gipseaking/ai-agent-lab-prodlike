import os
from collections.abc import AsyncGenerator
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

DATABASE_URL = URL.create(
    drivername="postgresql+asyncpg",
    username=os.environ["AGENT_DB_USER"],
    password=os.environ["AGENT_DB_PASSWORD"],
    host=os.environ["AGENT_DB_HOST"],
    port=int(os.environ.get("AGENT_DB_PORT", 5432)),
    database=os.environ["AGENT_DB_NAME"],
)
engine = create_async_engine(DATABASE_URL, echo=False, pool_pre_ping=True)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session