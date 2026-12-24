from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    status: Literal["ok"]
    database: Literal["ok"]


class ChatRequest(BaseModel):
    # str_strip_whitespace removes leading/trailing spaces before validation.
    model_config = ConfigDict(str_strip_whitespace=True)

    # max_length 100 matches sessions.id (String(100)) in agent-db.
    session_id: str = Field(min_length=1, max_length=100)
    message: str = Field(min_length=1, max_length=2000)


class ChatResponse(BaseModel):
    reply: str
    matched_products: list[str]
    called_tools: list[str]
