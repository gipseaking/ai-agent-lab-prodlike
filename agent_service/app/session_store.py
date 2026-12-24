from collections.abc import Sequence

from pydantic_ai.messages import ModelMessage, ModelMessagesTypeAdapter
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db import AsyncSessionLocal
from app.models import Message
from app.models import Session as ChatSession


class SessionStore:
    # Each method runs in its own transaction, so a failed append never leaves half a turn in agent-db.
    def __init__(self, session_factory: async_sessionmaker[AsyncSession] = AsyncSessionLocal) -> None:
        self._session_factory = session_factory

    async def get_or_create_session(self, session_id: str) -> None:
        # ON CONFLICT DO NOTHING keeps two concurrent first requests for one session_id from failing on the PK.
        stmt = insert(ChatSession).values(id=session_id).on_conflict_do_nothing(index_elements=["id"])
        async with self._session_factory() as session, session.begin():
            await session.execute(stmt)

    async def load_history(self, session_id: str) -> list[ModelMessage]:
        # Ordering by id (BigInteger autoincrement) gives insertion order; the (session_id, id) index serves this query.
        stmt = select(Message.payload).where(Message.session_id == session_id).order_by(Message.id)
        async with self._session_factory() as session:
            result = await session.execute(stmt)
            payloads = list(result.scalars().all())
        # Each row holds one serialized ModelMessage; the adapter restores ToolCallPart / ToolReturnPart too.
        return ModelMessagesTypeAdapter.validate_python(payloads)

    async def append_messages(self, session_id: str, messages: Sequence[ModelMessage]) -> None:
        if not messages:
            return
        # mode="json" yields JSON-safe dicts, which is what JSONB stores.
        dumped = ModelMessagesTypeAdapter.dump_python(list(messages), mode="json")
        rows = [Message(session_id=session_id, payload=item) for item in dumped]
        async with self._session_factory() as session, session.begin():
            session.add_all(rows)
