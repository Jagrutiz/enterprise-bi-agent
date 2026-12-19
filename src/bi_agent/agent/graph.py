from langgraph.graph import END, START, StateGraph

from bi_agent.agent import nodes
from bi_agent.agent.state import AgentState
from bi_agent.config import settings


def give_up(state: AgentState) -> dict:
    """Final node when every repair attempt has failed."""
    return {"status": "failed"}


def route_after_check(state: AgentState) -> str:
    """Blocked queries stop here. Safe queries continue to the database."""
    if state.get("status") == "blocked":
        return "stop"
    return "run_sql"


def route_after_run(state: AgentState) -> str:
    """No error: summarize. Error: repair while attempts remain, else give up."""
    if not state.get("error"):
        return "summarize"
    if state.get("retries", 0) < settings.max_retries:
        return "fix_sql"
    return "give_up"


def build_graph():
    """Wire the nodes into the self-correcting flowchart."""
    graph = StateGraph(AgentState)

    graph.add_node("load_schema", nodes.load_schema)
    graph.add_node("generate_sql", nodes.generate_sql)
    graph.add_node("check_sql", nodes.check_sql)
    graph.add_node("run_sql", nodes.run_sql)
    graph.add_node("fix_sql", nodes.fix_sql)
    graph.add_node("summarize", nodes.summarize)
    graph.add_node("give_up", give_up)

    graph.add_edge(START, "load_schema")
    graph.add_edge("load_schema", "generate_sql")
    graph.add_edge("generate_sql", "check_sql")
    graph.add_conditional_edges(
        "check_sql", route_after_check, {"stop": END, "run_sql": "run_sql"}
    )
    graph.add_conditional_edges(
        "run_sql",
        route_after_run,
        {"summarize": "summarize", "fix_sql": "fix_sql", "give_up": "give_up"},
    )
    graph.add_edge("fix_sql", "check_sql")
    graph.add_edge("summarize", END)
    graph.add_edge("give_up", END)

    return graph.compile()


def run_agent(question: str) -> dict:
    """Run the whole agent on one question and return the final state."""
    return build_graph().invoke({"question": question})