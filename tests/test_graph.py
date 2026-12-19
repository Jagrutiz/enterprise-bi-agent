from sqlalchemy import create_engine, text
from sqlalchemy.pool import StaticPool

from bi_agent.agent import graph, nodes


def make_practice_engine():
    engine = create_engine("sqlite://", poolclass=StaticPool)
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE shops (shop_id INTEGER, city TEXT)"))
        conn.execute(text("INSERT INTO shops VALUES (1, 'Pune'), (2, 'Mumbai')"))
    return engine


def setup_fakes(monkeypatch, answers):
    """Replace the database and Gemini with controlled stand-ins."""
    engine = make_practice_engine()
    calls = []
    replies = iter(answers)

    def fake_llm(prompt):
        calls.append(prompt)
        return next(replies, answers[-1])

    monkeypatch.setattr(nodes, "engine", engine)
    monkeypatch.setattr(nodes, "get_schema_text", lambda: "Table: shops")
    monkeypatch.setattr(nodes, "call_llm", fake_llm)
    return engine, calls


def test_happy_path(monkeypatch):
    setup_fakes(monkeypatch, ["SELECT city FROM shops", "Two cities."])
    final = graph.run_agent("Which cities have shops?")
    assert final["status"] == "success"
    assert len(final["rows"]) == 2
    assert final["summary"] == "Two cities."
    assert final["retries"] == 0


def test_self_correction_fixes_a_bad_query(monkeypatch):
    answers = ["SELECT city FROM shopz", "SELECT city FROM shops", "Two cities."]
    _, calls = setup_fakes(monkeypatch, answers)
    final = graph.run_agent("Which cities have shops?")
    assert final["status"] == "success"
    assert final["retries"] == 1
    assert "no such table: shopz" in calls[1]  # the repair prompt saw the error
    assert final["sql"] == "SELECT city FROM shops"


def test_gives_up_after_max_retries(monkeypatch):
    _, calls = setup_fakes(monkeypatch, ["SELECT city FROM shopz"])
    final = graph.run_agent("Which cities have shops?")
    assert final["status"] == "failed"
    assert final["retries"] == 3
    assert len(calls) == 4  # 1 first attempt + 3 repairs


def test_blocked_query_stops_without_retrying(monkeypatch):
    engine, calls = setup_fakes(monkeypatch, ["DROP TABLE shops"])
    final = graph.run_agent("Delete everything")
    assert final["status"] == "blocked"
    assert len(calls) == 1  # the agent did not ask Gemini to try again
    with engine.connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM shops")).scalar() == 2