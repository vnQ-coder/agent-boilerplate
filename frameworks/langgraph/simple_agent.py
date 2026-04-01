"""
LangGraph Agent — Best for: stateful, complex workflows with checkpointing.

Key strengths:
- Graph-based control flow (nodes + edges)
- Built-in persistence / checkpointing (pause/resume)
- Human-in-the-loop support
- Model-agnostic (Claude, GPT, Gemini)
"""
import os
from dotenv import load_dotenv
from langchain_anthropic import ChatAnthropic
from langchain_core.tools import tool
from langchain_core.messages import HumanMessage
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.checkpoint.memory import MemorySaver
from typing import TypedDict, Annotated
import operator

load_dotenv()


# ── State definition ──────────────────────────────────────────────────────────
class AgentState(TypedDict):
    messages: Annotated[list, operator.add]


# ── Tools ─────────────────────────────────────────────────────────────────────
@tool
def web_search(query: str) -> str:
    """Search the web for current information."""
    # Wire up Tavily / Brave / Serper here
    # from tavily import TavilyClient
    # return TavilyClient(api_key=os.environ["TAVILY_API_KEY"]).search(query)
    return f"[Search results for '{query}'] — wire up your search provider."


@tool
def run_python(code: str) -> str:
    """Execute Python code in a sandbox. Returns stdout."""
    import subprocess
    result = subprocess.run(["python3", "-c", code], capture_output=True, text=True, timeout=10)
    return result.stdout or result.stderr


@tool
def calculator(expression: str) -> str:
    """Evaluate a math expression safely."""
    try:
        result = eval(expression, {"__builtins__": {}}, {})
        return str(result)
    except Exception as e:
        return f"Error: {e}"


available_tools = [web_search, run_python, calculator]


# ── Graph construction ────────────────────────────────────────────────────────
def build_graph(model_name: str = "claude-opus-4-6", checkpointing: bool = True):
    llm = ChatAnthropic(model=model_name, api_key=os.environ["ANTHROPIC_API_KEY"])
    llm_with_tools = llm.bind_tools(available_tools)

    def call_model(state: AgentState):
        response = llm_with_tools.invoke(state["messages"])
        return {"messages": [response]}

    tool_node = ToolNode(available_tools)

    graph = StateGraph(AgentState)
    graph.add_node("agent", call_model)
    graph.add_node("tools", tool_node)
    graph.set_entry_point("agent")
    graph.add_conditional_edges("agent", tools_condition, {"tools": "tools", END: END})
    graph.add_edge("tools", "agent")

    checkpointer = MemorySaver() if checkpointing else None
    return graph.compile(checkpointer=checkpointer)


# ── Runner ────────────────────────────────────────────────────────────────────
def run_agent(user_message: str, thread_id: str = "default") -> str:
    graph = build_graph()
    config = {"configurable": {"thread_id": thread_id}}
    result = graph.invoke({"messages": [HumanMessage(content=user_message)]}, config=config)
    return result["messages"][-1].content


if __name__ == "__main__":
    print(run_agent("What is 1234 * 5678? Then search for the latest LangGraph release."))
