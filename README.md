# Enterprise Text-to-SQL & Self-Correcting BI Agent

Ask a business question in plain English. A LangGraph agent writes a safe, read-only SQL query, **fixes its own database errors** (up to 3 retries), and returns the data together with a short executive summary.

> Example: *"What is the total revenue by product category?"* returns the SQL, the rows, and a one-paragraph summary, in about few seconds.

## Features

- **Schema-aware SQL generation.** The agent reads the live database schema (tables, columns, primary and foreign keys) and gives it to Gemini, so the model uses real names and joins.
- **Two-layer SQL safety.** Every query must pass an AST-based guardrail (exactly one `SELECT` statement, no hidden `DROP`, `DELETE`, `UPDATE` or `INSERT`). Queries then run in a **read-only database transaction**, so the database itself refuses writes even if the guardrail had a bug.
- **Self-correction loop.** If the database returns an error, the failed SQL and the exact error message go back to Gemini for a repair, up to 3 times. Repaired SQL passes through the guardrail again.
- **Policy violations are never retried.** A blocked query ends the run immediately, so the model is never invited to look for a way around the rule.
- **Executive insights.** Results come with a short summary that uses only the returned data and never claims that other data is missing.
- **Resilient LLM calls.** Temporary Gemini errors (HTTP 429 and 5xx) are retried with exponential backoff.
- **Production-style API.** Async FastAPI, Pydantic validation (3 to 500 characters), Swagger docs, structured JSON logs, and a `/health` endpoint.
- **One-command deployment.** Docker Compose starts the API and PostgreSQL. The container runs as a non-root user and has a health check.
- **59 automated tests** covering the guardrail, the agent graph, the API and the retry logic. The tests need no API key and no internet.

## How it works

```mermaid
flowchart TD
    A[POST /api/v1/ask] --> B[load_schema]
    B --> C[generate_sql - Gemini]
    C --> D{check_sql - AST guardrail}
    D -- blocked --> X[Return status: blocked]
    D -- safe --> E[run_sql - read-only]
    E -- ok --> H[summarize - Gemini]
    E -- error, retries left --> F[fix_sql - Gemini sees SQL and error]
    F --> D
    E -- error, no retries left --> G[Return status: failed]
    H --> I[Return SQL, rows and summary]
```

## Tech stack

| Area | Tools |
|---|---|
| Language | Python 3.11 |
| Agent orchestration | LangGraph |
| LLM | Google Gemini (`gemini-3.5-flash-lite`, configurable) |
| API | FastAPI, Uvicorn, Pydantic |
| Database | PostgreSQL 16 (Docker), SQLite for local development |
| SQL access and parsing | SQLAlchemy, sqlglot |
| Logging | structlog (JSON) |
| Testing | pytest |
| Packaging | Docker, Docker Compose |

## Safety design

The agent never trusts the language model. Each defence works on its own, so a failure in one layer does not break the others.

1. **Validation of the input.** Questions are limited to 3 to 500 characters.
2. **AST guardrail.** `sqlglot` parses the SQL into a tree. The query is allowed only if it is a single `SELECT` (or `UNION`) with no write operation anywhere inside it. This stops tricks that keyword search misses, such as `SELECT 1; DROP TABLE x`, a comment inside a keyword, or a `DELETE` hidden in a `WITH` clause.
3. **Read-only transaction.** The database connection is switched to read-only mode (`PRAGMA query_only` on SQLite, `SET TRANSACTION READ ONLY` on PostgreSQL). This was tested on both databases: a `DELETE` sent directly to the execution step is refused by the database itself.
4. **Row limit.** At most 100 rows are fetched per query.
5. **No secret leaks.** The API key lives in `.env` and is never baked into the Docker image. Internal errors return a generic message to the client, and only the error type goes into the logs.

## Quick start (Docker)

You need Docker Desktop and a free [Gemini API key](https://aistudio.google.com/apikey).

```bash
git clone https://github.com/Jagrutiz/enterprise-bi-agent.git
cd enterprise-bi-agent
cp .env.example .env          # Windows PowerShell: Copy-Item .env.example .env
# open .env and set GEMINI_API_KEY=your_key
docker compose up -d --build
docker compose exec api python scripts/seed_db.py
```

Then open **http://localhost:8000/docs** (Swagger UI), choose `POST /api/v1/ask`, click **Try it out** and **Execute**.

Docker Compose starts the API and PostgreSQL, and it overrides `DATABASE_URL` so the container uses PostgreSQL. The `seed_db.py` step creates four tables (customers, products, orders, order_items) with 40 customers and 200 orders of reproducible sample data.

## Run locally without Docker (SQLite)

```bash
python -m venv .venv
.venv\Scripts\Activate.ps1      # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # then set GEMINI_API_KEY and use the SQLite DATABASE_URL line
export PYTHONPATH=src           # Windows PowerShell: $env:PYTHONPATH="src"
python scripts/seed_db.py
python -m uvicorn bi_agent.main:app --app-dir src --port 8000
```

Ask a question from the command line, without the API:

```bash
python scripts/ask_agent.py "Which city has the most customers?"
```

## Example

Request:

```json
{ "question": "What is the total revenue by product category?" }
```

Response (abridged):

```json
{
  "question": "What is the total revenue by product category?",
  "status": "success",
  "sql": "SELECT p.category, SUM(oi.quantity * oi.unit_price) AS total_revenue FROM products p JOIN order_items oi ON p.product_id = oi.product_id GROUP BY p.category ORDER BY total_revenue DESC;",
  "columns": ["category", "total_revenue"],
  "rows": [
    { "category": "Electronics", "total_revenue": 9827600 },
    { "category": "Furniture", "total_revenue": 5367800 },
    { "category": "Stationery", "total_revenue": 529000 }
  ],
  "summary": "Electronics generated the highest total revenue of ₹98,27,600, followed by Furniture with ₹53,67,800. Stationery recorded the lowest total revenue among the listed categories at ₹5,29,000.",
  "retries": 0,
  "error": null
}
```

A query that the guardrail blocks returns `"status": "blocked"` with the reason in `error` and no rows. A query that still fails after 3 repairs returns `"status": "failed"`.

## Benchmark

Measured with `python scripts/benchmark.py` against the Docker Compose stack (API plus PostgreSQL), using the Gemini free tier and the `gemini-3.5-flash-lite` model. The script sends 5 different business questions twice (10 requests) after one uncounted warm-up call, with a 10-second pause between requests.

| Metric | Result |
|---|---|
| Requests | 10 |
| Success rate | 100% |
| Median latency | 4.7 s |
| Fastest / slowest | 2.2 s / 7.1 s |
| Repairs needed | 0 |

Each request makes two Gemini calls (write the SQL, then write the summary), so most of the latency is the model's response time, and it varies with load. With only 10 requests, the slowest value is a rough upper bound, not a stable p95. An earlier run without the pause hit the free tier's rate limit (HTTP 429) on one request, which is why the benchmark paces its requests and why the client retries temporary errors.

## Tests

```bash
python -m pytest
```

| File | Tests | What it checks |
|---|---|---|
| `test_guardrails.py` | 24 | 8 safe queries pass, 15 unsafe ones are blocked, and the reason is given |
| `test_nodes.py` | 21 | SQL cleanup, each agent step, read-only execution, retry with backoff |
| `test_graph.py` | 4 | the whole agent: success, self-correction, giving up after 3 repairs, blocked queries |
| `test_api.py` | 7 | health check, validation, blocked queries, hidden internal errors |
| `test_schema_inspector.py` | 3 | tables, primary keys and foreign keys are described correctly |

The tests replace Gemini and the database with controlled stand-ins, so they run in about two seconds with no API key and no internet.

## Configuration

| Variable | Meaning | Default |
|---|---|---|
| `GEMINI_API_KEY` | Google Gemini API key | none (required) |
| `GEMINI_MODEL` | Gemini model name | `gemini-3.5-flash` |
| `DATABASE_URL` | SQLAlchemy database URL | `sqlite:///./bi_db.sqlite3` |
| `MAX_RETRIES` | Maximum SQL repair attempts | `3` |
| `LOG_LEVEL` | Log detail (`DEBUG`, `INFO`, `WARNING`, `ERROR`) | `INFO` |

## Project structure

```
src/bi_agent/
├── main.py              FastAPI app and startup
├── config.py            typed settings from .env
├── logging_config.py    structured JSON logging
├── api/                 routes and Pydantic request/response models
├── agent/               LangGraph state, prompts, nodes and graph
├── db/                  database connection and schema inspector
└── guardrails/          AST-based SQL validator
scripts/                 seed_db.py, ask_agent.py, benchmark.py
tests/                   59 automated tests
Dockerfile, docker-compose.yml
```

## Known limits

- **The sample data is synthetic.** It is generated with a fixed seed for reproducible demos.
- **Valid SQL is not always correct SQL.** The guardrail checks that a query is safe, not that it answers the question correctly. The summary is also written by an LLM from the returned rows.
- **No authentication.** The API has no login or per-user permissions, and the read-only guard does not restrict which tables a query may read.
- **Single question at a time.** The agent has no conversation memory.
- **Free-tier rate limits.** Heavy use can hit Gemini's request limits. Temporary errors are retried up to 3 times, after which the request fails.

## Possible next steps

- API authentication and per-user table access
- A set of reference questions with known answers, to measure SQL accuracy
- Caching of repeated questions
- A CI pipeline that runs the tests on every push