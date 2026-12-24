from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request, status
from pydantic_ai.exceptions import ModelHTTPError, ToolRetriesExceeded, UnexpectedModelBehavior
from pydantic_ai.messages import ModelResponse, ToolCallPart
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent import TOOL_NAMES, AgentDeps, get_agent
from app.crm_client import CRMClient, CRMError
from app.db import engine, get_db
from app.schemas import ChatRequest, ChatResponse, HealthResponse
from app.session_store import SessionStore

SessionDep = Annotated[AsyncSession, Depends(get_db)]
store = SessionStore()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Build the agent at startup so a missing AGENT_MODEL stops the boot instead of failing the first request.
    get_agent()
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
    return request.app.state.crm


CrmDep = Annotated[CRMClient, Depends(get_crm)]


@app.get("/health", response_model=HealthResponse)
async def health(session: SessionDep) -> HealthResponse:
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
    await store.get_or_create_session(payload.session_id)
    history = await store.load_history(payload.session_id)
    deps = AgentDeps(crm=crm, session_id=payload.session_id)
    try:
        result = await get_agent().run(payload.message, message_history=history, deps=deps)
    except (CRMError, ModelHTTPError, ToolRetriesExceeded, UnexpectedModelBehavior) as exc:
        # The turn is not saved on failure, so the history stays consistent with what the customer saw.
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="upstream dependency failed",
        ) from exc

    # Persist only this turn; the history already contains earlier messages.
    new_messages = result.new_messages()
    await store.append_messages(payload.session_id, new_messages)
    called_tools = [
        part.tool_name
        for message in new_messages
        if isinstance(message, ModelResponse)
        for part in message.parts
        if isinstance(part, ToolCallPart) and part.tool_name in TOOL_NAMES
    ]
    return ChatResponse(
        reply=result.output.reply,
        matched_products=result.output.matched_products,
        called_tools=called_tools,
    )
