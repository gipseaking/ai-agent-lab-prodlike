import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request, status
from pydantic_ai.exceptions import (
    ModelAPIError,
    ModelUnavailableError,
    ToolRetriesExceeded,
    UnexpectedModelBehavior,
)
from pydantic_ai.messages import ModelResponse, ToolCallPart
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent import TOOL_NAMES, AgentDeps, get_agent
from app.crm_client import CRMClient, CRMError
from app.db import engine, get_db
from app.schemas import ChatRequest, ChatResponse, HealthResponse
from app.session_store import SessionStore

logger = logging.getLogger(__name__)

SessionDep = Annotated[AsyncSession, Depends(get_db)]
# Stateless wrapper around AsyncSessionLocal, so one shared instance serves all requests.
store = SessionStore()

# Hint for clients when the LLM provider is overloaded (HTTP 503 Retry-After, in seconds).
RETRY_AFTER_SECONDS = "10"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Build the agent at startup so a missing AGENT_MODEL stops the boot instead of failing the first request.
    get_agent()
    # The CRM client is created once and stored on app.state. Its connection pool is reused by every request,
    # and it must be closed explicitly, because the pool lives outside any single request's lifetime.
    crm = CRMClient.from_env()
    app.state.crm = crm
    try:
        yield
    finally:
        # Close pooled connections on shutdown so both upstreams see clean disconnects.
        await crm.aclose()
        await engine.dispose()


app = FastAPI(title="agent-service", version="0.1.0", lifespan=lifespan)


def get_crm(request: Request) -> CRMClient:
    # FastAPI dependency: reads the client created in lifespan, so routes never construct their own.
    return request.app.state.crm


CrmDep = Annotated[CRMClient, Depends(get_crm)]


@app.get("/health", response_model=HealthResponse)
async def health(session: SessionDep) -> HealthResponse:
    # SELECT 1 round-trips to Postgres, so it proves the DB is reachable, not just that the process is alive.
    try:
        await session.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="database unavailable",
        ) from exc
    return HealthResponse(status="ok", database="ok")


@app.post("/chat", response_model=ChatResponse)
async def chat(payload: ChatRequest, crm: CrmDep) -> ChatResponse:
    # The session row must exist before messages reference it (FK sessions.id), so it is created first.
    await store.get_or_create_session(payload.session_id)
    history = await store.load_history(payload.session_id)
    deps = AgentDeps(crm=crm, session_id=payload.session_id)
    try:
        result = await get_agent().run(payload.message, message_history=history, deps=deps)
    except ModelUnavailableError as exc:
        # Transient provider overload (e.g. Gemini 503): the client may retry later.
        logger.exception("LLM provider unavailable for session %s", payload.session_id)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="language model is temporarily unavailable",
            headers={"Retry-After": RETRY_AFTER_SECONDS},
        ) from exc
    except (CRMError, ModelAPIError, ToolRetriesExceeded, UnexpectedModelBehavior) as exc:
        # Non-transient failure: retrying the same request would fail the same way.
        logger.exception("chat turn failed for session %s", payload.session_id)
        # The turn is not saved on failure, so the history stays consistent with what the customer saw.
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="upstream dependency failed",
        ) from exc

    # new_messages() returns only this run's messages. all_messages() would also include the loaded history,
    # and saving that again would duplicate every earlier turn in agent-db.
    new_messages = result.new_messages()
    await store.append_messages(payload.session_id, new_messages)
    # dict.fromkeys drops repeated tool names but keeps the order of the first call (dict keys are ordered since Python 3.7).
    called_tools = list(
        dict.fromkeys(
            part.tool_name
            for message in new_messages
            if isinstance(message, ModelResponse)
            for part in message.parts
            if isinstance(part, ToolCallPart) and part.tool_name in TOOL_NAMES
        )
    )
    return ChatResponse(
        reply=result.output.reply,
        matched_products=result.output.matched_products,
        called_tools=called_tools,
    )
