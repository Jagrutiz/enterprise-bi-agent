import time
from functools import lru_cache

from google import genai
from google.genai import types

from bi_agent.config import settings
from bi_agent.agent.prompts import (
    build_fix_prompt,
    build_sql_prompt,
    build_summary_prompt,
)
from bi_agent.agent.state import AgentState
from bi_agent.db.schema_inspector import get_schema_text
from bi_agent.guardrails.sql_validator import validate_sql
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from bi_agent.db.connection import engine

@lru_cache(maxsize=1)
def _get_client() -> genai.Client:
    """Create the Gemini client once, the first time it is needed."""
    return genai.Client(
        api_key=settings.gemini_api_key,
        http_options=types.HttpOptions(timeout=30000),
    )


RETRYABLE_CODES = {429, 500, 502, 503, 504}
LLM_ATTEMPTS = 3


def call_llm(prompt: str) -> str:
    """Send a prompt to Gemini, retrying temporary errors with a growing pause."""
    for attempt in range(1, LLM_ATTEMPTS + 1):
        try:
            response = _get_client().models.generate_content(
                model=settings.gemini_model,
                contents=prompt,
            )
            return response.text or ""
        except Exception as exc:
            code = getattr(exc, "code", None)
            if code not in RETRYABLE_CODES or attempt == LLM_ATTEMPTS:
                raise
            time.sleep(2**attempt)  # waits 2 seconds, then 4 seconds
    return ""


def clean_sql(text: str) -> str:
    """Remove the fenced-block wrapping that Gemini often puts around SQL."""
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()[1:]  # drop the opening fence line
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]  # drop the closing fence line
        text = "\n".join(lines)
    return text.strip()

def load_schema(state: AgentState) -> dict:
    """Node 1: read the live database schema and reset the counters."""
    return {"schema": get_schema_text(), "retries": 0, "error": ""}


def generate_sql(state: AgentState) -> dict:
    """Node 2: ask Gemini to write SQL for the question."""
    prompt = build_sql_prompt(state["question"], state["schema"])
    return {"sql": clean_sql(call_llm(prompt))}

def check_sql(state: AgentState) -> dict:
    """Node 3: run the safety guardrail on the SQL before it touches the database."""
    result = validate_sql(state["sql"])
    if not result.is_safe:
        return {"status": "blocked", "error": result.reason}
    return {"error": ""}

MAX_ROWS = 100

# Tells each kind of database to refuse any write on this connection.
READ_ONLY_SETUP = {
    "sqlite": "PRAGMA query_only = ON",
    "postgresql": "SET TRANSACTION READ ONLY",
}


def run_sql(state: AgentState) -> dict:
    """Node 4: run the checked SQL read-only and capture any database error."""
    dialect = engine.dialect.name
    try:
        with engine.connect() as conn:
            setup = READ_ONLY_SETUP.get(dialect)
            if setup:
                conn.exec_driver_sql(setup)
            try:
                result = conn.execute(text(state["sql"]))
                columns = list(result.keys())
                rows = [dict(row) for row in result.mappings().fetchmany(MAX_ROWS)]
            finally:
                if dialect == "sqlite":
                    conn.exec_driver_sql("PRAGMA query_only = OFF")
            conn.rollback()
    except SQLAlchemyError as exc:
        return {"error": str(getattr(exc, "orig", exc))}
    return {"columns": columns, "rows": rows, "error": ""}

def fix_sql(state: AgentState) -> dict:
    """Node 5: send the failed SQL and its error back to Gemini for a repair."""
    prompt = build_fix_prompt(
        state["question"], state["schema"], state["sql"], state["error"]
    )
    return {
        "sql": clean_sql(call_llm(prompt)),
        "retries": state.get("retries", 0) + 1,
    }

def summarize(state: AgentState) -> dict:
    """Node 6: turn the result rows into a short executive summary."""
    rows = state.get("rows", [])
    if not rows:
        return {
            "summary": "No matching data was found for this question.",
            "status": "success",
        }
    prompt = build_summary_prompt(state["question"], state["columns"], rows)
    try:
        summary = call_llm(prompt).strip()
    except Exception:
        summary = "The query succeeded, but a summary could not be generated."
    return {"summary": summary, "status": "success"}