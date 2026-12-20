from typing import Any, Literal

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    """What a client sends to the API."""

    question: str = Field(
        min_length=3,
        max_length=500,
        description="A business question in plain English.",
        examples=["What is the total revenue by product category?"],
    )


class AskResponse(BaseModel):
    """What the API sends back."""

    question: str
    status: Literal["success", "blocked", "failed"]
    sql: str | None = None
    columns: list[str] = []
    rows: list[dict[str, Any]] = []
    summary: str = ""
    retries: int = 0
    error: str | None = None
    latency_ms: int = 0