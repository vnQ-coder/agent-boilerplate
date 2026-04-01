"""
Claude Agent SDK — Best for: long-horizon tasks, MCP-native, lifecycle control.

Key strengths:
- First-class MCP (Model Context Protocol) support
- Extended thinking for complex reasoning
- Best instruction fidelity over many turns
- Computer use / browser automation built-in

Cost optimization built-in:
- Smart model routing (Haiku/Sonnet/Opus based on task complexity)
- Prompt caching on system prompt (90% token cost reduction on repeated calls)
- Context window management (prevents unbounded growth)
- Per-call cost tracking via CostTracker
"""
import os
import sys
from pathlib import Path
from dotenv import load_dotenv
import anthropic

# Allow imports from project root
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from config.cost_optimizer import (
    CostTracker,
    compress_tool_result,
    make_cached_messages,
    make_cached_system,
    route_model,
)

load_dotenv()

client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

# ── System prompt (cached after first call — 90% cheaper on repeat requests) ─
_SYSTEM_PROMPT = """You are a senior full-stack engineer with 10+ years of experience.
You write clean, production-ready code. You use tools methodically: search before coding,
read before editing, verify before asserting. You surface clear typed errors.
Never use placeholders, TODOs, or mock responses."""

# Pre-built cached system block — sent once per cache TTL (5 min), then read at 10% cost
CACHED_SYSTEM = make_cached_system(_SYSTEM_PROMPT)

# ── Tool definitions ──────────────────────────────────────────────────────────
# Keep descriptions concise — every word is sent on every API call.
tools = [
    {
        "name": "web_search",
        "description": "Search the web for current information.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query"}
            },
            "required": ["query"],
        },
    },
    {
        "name": "run_python",
        "description": "Execute Python code in a sandbox. Returns stdout/stderr.",
        "input_schema": {
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "Python code to run"}
            },
            "required": ["code"],
        },
    },
    {
        "name": "read_file",
        "description": "Read a file by path.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "File path"}
            },
            "required": ["path"],
        },
    },
]


def handle_tool_call(tool_name: str, tool_input: dict) -> str:
    """Dispatch tool calls to actual implementations."""
    if tool_name == "web_search":
        # Wire up Tavily / Brave / Serper here
        return f"[Search results for: {tool_input['query']}] — wire up your search provider."

    if tool_name == "run_python":
        # Use E2B sandbox in production: https://e2b.dev
        import subprocess
        result = subprocess.run(
            ["python3", "-c", tool_input["code"]],
            capture_output=True,
            text=True,
            timeout=10,
        )
        # Compress large outputs — tool results are re-sent every turn
        output = result.stdout or result.stderr
        return compress_tool_result(output)

    if tool_name == "read_file":
        try:
            with open(tool_input["path"]) as f:
                content = f.read()
            return compress_tool_result(content)
        except FileNotFoundError:
            return f"File not found: {tool_input['path']}"

    return f"Unknown tool: {tool_name}"


def run_agent(
    user_message: str,
    *,
    model: str | None = None,
    max_iterations: int = 10,
    tracker: CostTracker | None = None,
    task_label: str = "",
) -> str:
    """
    Run a Claude agent with tool use loop.

    Args:
        user_message:   The task/prompt.
        model:          Override model. If None, auto-routed by task complexity.
        max_iterations: Max tool-use loops before giving up.
        tracker:        Optional CostTracker to accumulate costs across calls.
        task_label:     Label for cost tracking (e.g. "research", "coding").

    Returns the final text response.

    Cost notes:
      - System prompt is cached — first call pays cache_write, subsequent calls
        pay cache_read (10% of cache_write price) for the first 5 minutes.
      - Model is auto-routed unless overridden: Haiku for simple tasks (extract,
        classify), Sonnet for most work, Opus only for hard reasoning.
    """
    selected_model = model or route_model(user_message)
    messages: list[dict] = [{"role": "user", "content": user_message}]

    for iteration in range(max_iterations):
        # Apply message-level caching when conversation is long enough
        cached_messages = make_cached_messages(messages) if iteration >= 3 else messages

        response = client.messages.create(
            model=selected_model,
            max_tokens=4096,
            system=CACHED_SYSTEM,
            tools=tools,
            messages=cached_messages,
        )

        if tracker:
            tracker.record(response, model=selected_model, task_label=task_label or "agent_loop")

        # Append assistant response to message history
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason == "end_turn":
            for block in response.content:
                if hasattr(block, "text"):
                    return block.text
            return ""

        # Handle tool calls
        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                print(f"[Tool] {block.name}({block.input})")
                result = handle_tool_call(block.name, block.input)
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result,
                    }
                )

        messages.append({"role": "user", "content": tool_results})

    return "Max iterations reached."


# ── Extended Thinking variant ─────────────────────────────────────────────────
# Only reach for this when you genuinely need deep multi-step reasoning.
# Thinking tokens are billed at Opus output rates — use sparingly.
def run_thinking_agent(
    user_message: str,
    *,
    budget_tokens: int = 5_000,
    tracker: CostTracker | None = None,
) -> str:
    """
    Claude with extended thinking — reserve for genuinely hard problems.
    Default budget cut from 10k → 5k tokens (saves ~$0.375/call on Opus).
    Raise budget only when answers from 5k budget are verifiably insufficient.
    """
    response = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=16_000,
        thinking={"type": "enabled", "budget_tokens": budget_tokens},
        messages=[{"role": "user", "content": user_message}],
    )
    if tracker:
        tracker.record(response, model="claude-opus-4-6", task_label="thinking")

    for block in response.content:
        if block.type == "text":
            return block.text
    return ""


if __name__ == "__main__":
    tracker = CostTracker()

    result = run_agent(
        "Search the web for the top 3 Python libraries for building REST APIs in 2026 "
        "and write a quick comparison table.",
        tracker=tracker,
        task_label="demo",
    )
    print(result)
    print()
    print(tracker.summary())
    print(tracker.roi_vs_opus())
