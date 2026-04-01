"""
LangGraph Multi-Agent — Supervisor pattern.

Architecture:
  Supervisor → routes tasks → Researcher | Coder | Writer
  Each sub-agent has specialized tools.
"""
import os
from dotenv import load_dotenv
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import tool
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from typing import TypedDict, Annotated, Literal
import operator

load_dotenv()

llm = ChatAnthropic(model="claude-opus-4-6", api_key=os.environ["ANTHROPIC_API_KEY"])


# ── State ─────────────────────────────────────────────────────────────────────
class SupervisorState(TypedDict):
    messages: Annotated[list, operator.add]
    next_agent: str
    final_answer: str


# ── Specialized agents ────────────────────────────────────────────────────────
def researcher_agent(state: SupervisorState) -> dict:
    """Researches topics using search tools."""
    system = "You are a research specialist. Find accurate, up-to-date information."
    response = llm.invoke([SystemMessage(content=system)] + state["messages"])
    return {"messages": [response]}


def coder_agent(state: SupervisorState) -> dict:
    """Writes and reviews code."""
    system = "You are a senior software engineer. Write clean, production-ready code with tests."
    response = llm.invoke([SystemMessage(content=system)] + state["messages"])
    return {"messages": [response]}


def writer_agent(state: SupervisorState) -> dict:
    """Drafts documents, reports, and copy."""
    system = "You are a professional technical writer. Write clear, concise, well-structured content."
    response = llm.invoke([SystemMessage(content=system)] + state["messages"])
    return {"messages": [response]}


def supervisor(state: SupervisorState) -> dict:
    """Routes tasks to the right specialist or ends."""
    system = """You are a supervisor managing a team of specialists:
- researcher: for information gathering, web search, fact-checking
- coder: for writing, reviewing, or debugging code
- writer: for drafts, reports, summaries, documentation
- FINISH: when the task is complete

Respond with ONLY one word: researcher, coder, writer, or FINISH."""

    response = llm.invoke([SystemMessage(content=system)] + state["messages"])
    next_agent = response.content.strip().lower()
    if next_agent not in ("researcher", "coder", "writer"):
        next_agent = "FINISH"
    return {"next_agent": next_agent}


def route(state: SupervisorState) -> Literal["researcher", "coder", "writer", "__end__"]:
    return "__end__" if state["next_agent"] == "FINISH" else state["next_agent"]


# ── Build graph ───────────────────────────────────────────────────────────────
def build_supervisor_graph():
    graph = StateGraph(SupervisorState)
    graph.add_node("supervisor", supervisor)
    graph.add_node("researcher", researcher_agent)
    graph.add_node("coder", coder_agent)
    graph.add_node("writer", writer_agent)

    graph.set_entry_point("supervisor")
    graph.add_conditional_edges("supervisor", route)
    graph.add_edge("researcher", "supervisor")
    graph.add_edge("coder", "supervisor")
    graph.add_edge("writer", "supervisor")

    return graph.compile(checkpointer=MemorySaver())


def run_supervisor(task: str) -> str:
    graph = build_supervisor_graph()
    config = {"configurable": {"thread_id": "supervisor-1"}}
    result = graph.invoke(
        {"messages": [HumanMessage(content=task)], "next_agent": "", "final_answer": ""},
        config=config,
    )
    return result["messages"][-1].content


if __name__ == "__main__":
    result = run_supervisor(
        "Research the top 3 vector databases in 2026, then write a Python snippet "
        "showing how to insert and query embeddings in each, then write an executive summary."
    )
    print(result)
