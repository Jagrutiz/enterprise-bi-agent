from fastapi.testclient import TestClient

from bi_agent.api import routes
from bi_agent.main import app

client = TestClient(app)


def test_health_when_database_is_up(monkeypatch):
    monkeypatch.setattr(routes, "check_connection", lambda: True)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "up"}


def test_health_when_database_is_down(monkeypatch):
    monkeypatch.setattr(routes, "check_connection", lambda: False)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "degraded", "database": "down"}


def test_ask_returns_the_agent_result(monkeypatch):
    fake_state = {
        "status": "success",
        "sql": "SELECT 1",
        "columns": ["x"],
        "rows": [{"x": 1}],
        "summary": "One row.",
        "retries": 0,
    }
    monkeypatch.setattr(routes, "run_agent", lambda question: fake_state)
    response = client.post("/api/v1/ask", json={"question": "How many?"})
    body = response.json()
    assert response.status_code == 200
    assert body["status"] == "success"
    assert body["rows"] == [{"x": 1}]
    assert body["summary"] == "One row."
    assert body["error"] is None
    assert body["latency_ms"] >= 0


def test_ask_reports_a_blocked_query(monkeypatch):
    fake_state = {
        "status": "blocked",
        "sql": "DROP TABLE customers",
        "error": "Only SELECT queries are allowed (found Drop).",
    }
    monkeypatch.setattr(routes, "run_agent", lambda question: fake_state)
    response = client.post("/api/v1/ask", json={"question": "Delete everything"})
    body = response.json()
    assert response.status_code == 200
    assert body["status"] == "blocked"
    assert body["rows"] == []
    assert "Only SELECT" in body["error"]


def test_ask_rejects_a_too_short_question(monkeypatch):
    def must_not_be_called(question):
        raise AssertionError("the agent must not run for invalid input")

    monkeypatch.setattr(routes, "run_agent", must_not_be_called)
    response = client.post("/api/v1/ask", json={"question": "hi"})
    assert response.status_code == 422


def test_ask_rejects_a_too_long_question():
    response = client.post("/api/v1/ask", json={"question": "a" * 501})
    assert response.status_code == 422


def test_ask_hides_internal_errors(monkeypatch):
    def crash(question):
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr(routes, "run_agent", crash)
    response = client.post("/api/v1/ask", json={"question": "How many?"})
    assert response.status_code == 500
    assert "secret" not in response.text