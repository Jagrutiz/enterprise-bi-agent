from contextlib import asynccontextmanager

from fastapi import FastAPI

from bi_agent.api.routes import router
from bi_agent.logging_config import get_logger, setup_logging

setup_logging()
log = get_logger("app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("service_started")
    yield
    log.info("service_stopped")


app = FastAPI(
    title="Enterprise Text-to-SQL BI Agent",
    description=(
        "Ask business questions in plain English. A LangGraph agent writes safe, "
        "read-only SQL, fixes its own database errors (up to 3 retries) and "
        "returns the data with an executive summary."
    ),
    version="1.0.0",
    lifespan=lifespan,
)
app.include_router(router)