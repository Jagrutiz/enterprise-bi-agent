from bi_agent.db.connection import engine

DIALECT = engine.dialect.name  # "sqlite" now, "postgresql" after Milestone 6

MAX_ROWS_IN_SUMMARY = 20


def build_sql_prompt(question: str, schema: str) -> str:
    """Prompt for the first attempt at writing SQL."""
    return f"""You are an expert {DIALECT} SQL analyst.
Write exactly one {DIALECT} SELECT query that answers the question.

Rules:
- Use only the tables and columns listed in the schema.
- Write read-only SQL. Never modify data.
- If the question asks which, most, top or highest, also return the number you ranked by as a column.
- Return only the SQL query, with no explanation.

Database schema:
{schema}

Question: {question}"""


def build_fix_prompt(question: str, schema: str, bad_sql: str, error: str) -> str:
    """Prompt for repairing a query that failed."""
    return f"""You are an expert {DIALECT} SQL analyst.
The SQL query below failed. Fix it so it answers the question.

Rules:
- Use only the tables and columns listed in the schema.
- Write read-only SQL. Never modify data.
- If the question asks which, most, top or highest, also return the number you ranked by as a column.
- Return only the corrected SQL query, with no explanation.

Database schema:
{schema}

Question: {question}

Failed SQL:
{bad_sql}

Error message:
{error}"""


def build_summary_prompt(question: str, columns: list[str], rows: list[dict]) -> str:
    """Prompt for a short business summary of the query result."""
    shown = rows[:MAX_ROWS_IN_SUMMARY]
    note = ""
    if len(rows) > MAX_ROWS_IN_SUMMARY:
        note = f"\n(Only the first {MAX_ROWS_IN_SUMMARY} of {len(rows)} rows are shown.)"
    return f"""You are a business analyst writing for an executive.
Summarize the query result in 2 to 3 plain sentences.

Rules:
- Use only the data provided. Do not invent numbers.
- Mention the most important figure or finding first.
- Money amounts are in Indian rupees. Write them with the ₹ symbol, never $.
- The rows may be only a partial view, such as a top result. Describe only what the rows show. Never claim that other data is missing or does not exist.
- If the result is empty, say that no matching data was found.

Question: {question}

Columns: {columns}
Rows: {shown}{note}"""