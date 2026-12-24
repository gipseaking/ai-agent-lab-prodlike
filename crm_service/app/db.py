import os
from collections.abc import AsyncGenerator
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

# URL.create takes the parts separately and escapes them when rendering the DSN,
# so special characters in the password cannot break the connection string.
# All values come from env vars: the single source of truth for hosts and credentials.
DATABASE_URL = URL.create(
    drivername="postgresql+asyncpg",
    username=os.environ["CRM_DB_USER"],
    password=os.environ["CRM_DB_PASSWORD"],
    host=os.environ["CRM_DB_HOST"],
    port=int(os.environ.get("CRM_DB_PORT", 5432)),
    database=os.environ["CRM_DB_NAME"],
)

# The engine owns one connection pool shared by all requests in this process.
# pool_pre_ping runs a cheap check before handing out a pooled connection, so a connection
# dropped by Postgres (restart, idle timeout) is replaced instead of failing the request.
engine = create_async_engine(DATABASE_URL, echo=False, pool_pre_ping=True)

# expire_on_commit=False keeps loaded attributes readable after commit().
# In async code a lazy load of an expired attribute cannot run implicitly, so it would raise.
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    # Used through Depends: FastAPI runs this generator per request.
    # Leaving "async with" closes the session and returns its connection to the pool.
    async with AsyncSessionLocal() as session:
        yield session