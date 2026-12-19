from bi_agent.agent.nodes import clean_sql
from bi_agent.agent import nodes
from sqlalchemy import create_engine, text
from sqlalchemy.pool import StaticPool


def test_removes_sql_fence():
    raw = "```sql\nSELECT * FROM customers;\n```"
    assert clean_sql(raw) == "SELECT * FROM customers;"


def test_removes_plain_fence():
    raw = "```\nSELECT 1\n```"
    assert clean_sql(raw) == "SELECT 1"


def test_leaves_plain_sql_alone():
    assert clean_sql("SELECT 1") == "SELECT 1"


def test_trims_extra_whitespace():
    assert clean_sql("   SELECT 1  \n") == "SELECT 1"

def test_generate_sql_cleans_the_llm_answer(monkeypatch):
    monkeypatch.setattr(nodes, "call_llm", lambda prompt: "```sql\nSELECT 1\n```")
    state = {"question": "Test?", "schema": "Table: t"}
    assert nodes.generate_sql(state) == {"sql": "SELECT 1"}


def test_generate_sql_sends_question_and_schema(monkeypatch):
    seen = {}

    def fake_llm(prompt):
        seen["prompt"] = prompt
        return "SELECT 1"

    monkeypatch.setattr(nodes, "call_llm", fake_llm)
    nodes.generate_sql({"question": "How many shops?", "schema": "Table: shops"})
    assert "How many shops?" in seen["prompt"]
    assert "Table: shops" in seen["prompt"]


def test_load_schema_resets_counters(monkeypatch):
    monkeypatch.setattr(nodes, "get_schema_text", lambda: "Table: t")
    update = nodes.load_schema({"question": "x"})
    assert update == {"schema": "Table: t", "retries": 0, "error": ""}

def test_check_sql_allows_a_select():
    assert nodes.check_sql({"sql": "SELECT 1"}) == {"error": ""}


def test_check_sql_blocks_a_drop():
    update = nodes.check_sql({"sql": "DROP TABLE customers"})
    assert update["status"] == "blocked"
    assert update["error"] != ""


def test_check_sql_blocks_a_hidden_second_statement():
    update = nodes.check_sql({"sql": "SELECT 1; DELETE FROM orders"})
    assert update["status"] == "blocked"

def make_practice_engine():
    engine = create_engine("sqlite://", poolclass=StaticPool)
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE shops (shop_id INTEGER, city TEXT)"))
        conn.execute(text("INSERT INTO shops VALUES (1, 'Pune'), (2, 'Mumbai')"))
    return engine


def test_run_sql_returns_rows(monkeypatch):
    monkeypatch.setattr(nodes, "engine", make_practice_engine())
    update = nodes.run_sql({"sql": "SELECT city FROM shops ORDER BY shop_id"})
    assert update["columns"] == ["city"]
    assert update["rows"] == [{"city": "Pune"}, {"city": "Mumbai"}]
    assert update["error"] == ""


def test_run_sql_captures_database_error(monkeypatch):
    monkeypatch.setattr(nodes, "engine", make_practice_engine())
    update = nodes.run_sql({"sql": "SELECT city FROM shopz"})
    assert "no such table" in update["error"]
    assert "rows" not in update


def test_run_sql_database_refuses_writes(monkeypatch):
    test_engine = make_practice_engine()
    monkeypatch.setattr(nodes, "engine", test_engine)
    update = nodes.run_sql({"sql": "DELETE FROM shops"})
    assert update["error"] != ""
    with test_engine.connect() as conn:
        count = conn.execute(text("SELECT COUNT(*) FROM shops")).scalar()
    assert count == 2

def test_fix_sql_sends_failed_sql_and_error(monkeypatch):
    seen = {}

    def fake_llm(prompt):
        seen["prompt"] = prompt
        return "```sql\nSELECT COUNT(*) FROM customers\n```"

    monkeypatch.setattr(nodes, "call_llm", fake_llm)
    state = {
        "question": "How many customers?",
        "schema": "Table: customers",
        "sql": "SELECT COUNT(*) FROM custmers",
        "error": "no such table: custmers",
        "retries": 1,
    }
    update = nodes.fix_sql(state)
    assert update["sql"] == "SELECT COUNT(*) FROM customers"
    assert "SELECT COUNT(*) FROM custmers" in seen["prompt"]
    assert "no such table: custmers" in seen["prompt"]


def test_fix_sql_counts_attempts(monkeypatch):
    monkeypatch.setattr(nodes, "call_llm", lambda prompt: "SELECT 1")
    base = {"question": "q", "schema": "s", "sql": "bad", "error": "oops"}
    assert nodes.fix_sql({**base, "retries": 1})["retries"] == 2
    assert nodes.fix_sql(base)["retries"] == 1

def test_summarize_uses_gemini_for_rows(monkeypatch):
    monkeypatch.setattr(nodes, "call_llm", lambda prompt: "  Pune leads with 9.  ")
    state = {
        "question": "Which city has the most customers?",
        "columns": ["city"],
        "rows": [{"city": "Pune"}],
    }
    update = nodes.summarize(state)
    assert update == {"summary": "Pune leads with 9.", "status": "success"}


def test_summarize_skips_gemini_when_no_rows(monkeypatch):
    def must_not_be_called(prompt):
        raise AssertionError("Gemini should not be called for empty results")

    monkeypatch.setattr(nodes, "call_llm", must_not_be_called)
    update = nodes.summarize({"question": "q", "columns": ["x"], "rows": []})
    assert update["summary"] == "No matching data was found for this question."
    assert update["status"] == "success"


def test_summarize_survives_a_gemini_failure(monkeypatch):
    def broken_llm(prompt):
        raise RuntimeError("504 DEADLINE_EXCEEDED")

    monkeypatch.setattr(nodes, "call_llm", broken_llm)
    state = {"question": "q", "columns": ["city"], "rows": [{"city": "Pune"}]}
    update = nodes.summarize(state)
    assert update["status"] == "success"
    assert "could not be generated" in update["summary"]