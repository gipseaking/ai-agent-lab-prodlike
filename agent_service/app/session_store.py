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
        # The factory is injectable so tests can point the store at a different database.
        self._session_factory = session_factory

    async def get_or_create_session(self, session_id: str) -> None:
        # ON CONFLICT DO NOTHING keeps two concurrent first requests for one session_id from failing on the PK.
        # Plain SELECT-then-INSERT would race: both requests could see "no row" and the second INSERT would fail.
        stmt = insert(ChatSession).values(id=session_id).on_conflict_do_nothing(index_elements=["id"])
        async with self._session_factory() as session, session.begin():
            await session.execute(stmt)

    async def load_history(self, session_id: str) -> list[ModelMessage]:
        # Ordering by id (BigInteger autoincrement) gives insertion order; the (session_id, id) index serves this query.
        stmt = select(Message.payload).where(Message.session_id == session_id).order_by(Message.id)
        async with self._session_factory() as session:
            result = await session.execute(stmt)
            payloads = list(result.scalars().all())
        # Each row holds one serialized ModelMessage. validate_python rebuilds the typed dataclasses
        # (ModelRequest / ModelResponse and their parts), so ToolCallPart / ToolReturnPart come back as objects, not dicts.
        return ModelMessagesTypeAdapter.validate_python(payloads)

    async def append_messages(self, session_id: str, messages: Sequence[ModelMessage]) -> None:
        if not messages:
            # Nothing to write: skip the transaction entirely instead of opening one for an empty insert.
            return
        # mode="json" yields JSON-safe dicts (datetimes become strings), which is what JSONB stores.
        dumped = ModelMessagesTypeAdapter.dump_python(list(messages), mode="json")
        rows = [Message(session_id=session_id, payload=item) for item in dumped]
        async with self._session_factory() as session, session.begin():
            session.add_all(rows)

