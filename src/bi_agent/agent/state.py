from typing import Any, TypedDict


class AgentState(TypedDict, total=False):
    """The shared notepad that every step of the agent reads and updates."""

    question: str
    schema: str
    sql: str
    error: str
    columns: list[str]
    rows: list[dict[str, Any]]
    summary: str
    retries: int
    status: str