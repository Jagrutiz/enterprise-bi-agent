import asyncio
import time

from fastapi import APIRouter, HTTPException

from bi_agent.agent.graph import run_agent
from bi_agent.api.schemas import AskRequest, AskResponse
from bi_agent.db.connection import check_connection
from bi_agent.logging_config import get_logger

router = APIRouter()
log = get_logger("api")


@router.get("/health")
async def health() -> dict:
    """Tell monitoring tools whether the service and its database are up."""
    database_up = await asyncio.to_thread(check_connection)
    return {
        "status": "ok" if database_up else "degraded",
        "database": "up" if database_up else "down",
    }


@router.post("/api/v1/ask", response_model=AskResponse)
async def ask(request: AskRequest) -> AskResponse:
    """Answer a business question with SQL, data and an executive summary."""
    start = time.perf_counter()
    log.info("question_received", question=request.question)

    try:
        final = await asyncio.to_thread(run_agent, request.question)
    except Exception as exc:
        log.error(
            "agent_crashed",
            error_type=type(exc).__name__,
            status_code=getattr(exc, "code", None),
        )
        raise HTTPException(
            status_code=500,
            detail="The agent failed unexpectedly. Please try again.",
        )

    latency_ms = int((time.perf_counter() - start) * 1000)
    response = AskResponse(
        question=request.question,
        status=final.get("status", "failed"),
        sql=final.get("sql"),
        columns=final.get("columns", []),
        rows=final.get("rows", []),
        summary=final.get("summary", ""),
        retries=final.get("retries", 0),
        error=final.get("error") or None,
        latency_ms=latency_ms,
    )
    log.info(
        "agent_finished",
        status=response.status,
        retries=response.retries,
        latency_ms=latency_ms,
    )
    return response