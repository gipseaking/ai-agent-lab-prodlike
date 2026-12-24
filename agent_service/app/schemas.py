from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    # Literal (not str) makes the only valid value explicit in the OpenAPI schema.
    status: Literal["ok"]
    database: Literal["ok"]


class ChatRequest(BaseModel):
    # str_strip_whitespace removes leading/trailing spaces before validation, so "  " fails min_length.
    model_config = ConfigDict(str_strip_whitespace=True)

    # max_length 100 matches sessions.id (String(100)) in agent-db: a longer id would fail the INSERT with a DB error
    # instead of a clean 422, so the limit is enforced at the API boundary first.
    session_id: str = Field(min_length=1, max_length=100)
    # The 2000 cap bounds prompt size and token cost; one oversized message could otherwise flood the context window.
    message: str = Field(min_length=1, max_length=2000)


class ChatResponse(BaseModel):
    # Lists are required (no default): the response shape is stable even when the model returns nothing.
    reply: str
    matched_products: list[str]
    called_tools: list[str]
