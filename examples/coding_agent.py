"""
Coding Agent — writes, tests, and iterates on code autonomously.

Stack: Claude Opus 4.6 + E2B sandbox + GitHub MCP
Pattern: Write → Execute → Debug → Iterate
"""
import os
from dotenv import load_dotenv
import anthropic

load_dotenv()

client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

SYSTEM_PROMPT = """You are an expert software engineer. When given a coding task:
1. Think through the design first (architecture, edge cases, dependencies)
2. Write clean, well-commented code
3. Execute it to verify it works
4. Fix any errors — read the full error message before guessing a fix
5. Add tests for the core functionality
6. Return the final working code with a brief explanation

Code quality standards:
- Clear variable/function names
- Handle edge cases and errors
- Include docstrings for functions
- Write at least one test
"""

tools = [
    {
        "name": "run_code",
        "description": "Execute Python code in a secure sandbox. Returns stdout and stderr.",
        "input_schema": {
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "Python code to execute"},
                "filename": {"type": "string", "description": "Optional filename for context", "default": "solution.py"}
            },
            "required": ["code"]
        }
    },
    {
        "name": "install_package",
        "description": "Install a Python package in the sandbox.",
        "input_schema": {
            "type": "object",
            "properties": {
                "package": {"type": "string"}
            },
            "required": ["package"]
        }
    },
    {
        "name": "web_search",
        "description": "Search for documentation, examples, or error solutions.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"}
            },
            "required": ["query"]
        }
    }
]

# Shared sandbox context across tool calls
_sandbox = None

def get_sandbox():
    global _sandbox
    if _sandbox is None:
        from e2b_code_interpreter import Sandbox
        _sandbox = Sandbox(api_key=os.environ.get("E2B_API_KEY"))
    return _sandbox


def handle_tool(name: str, args: dict) -> str:
    if name == "run_code":
        try:
            sandbox = get_sandbox()
            execution = sandbox.run_code(args["code"])
            output = "\n".join(str(r) for r in execution.results) if execution.results else ""
            error = execution.error.value if execution.error else ""
            return f"STDOUT:\n{output}\n\nSTDERR:\n{error}" if error else f"STDOUT:\n{output}"
        except Exception:
            # Fallback to local subprocess (dev only)
            import subprocess
            result = subprocess.run(["python3", "-c", args["code"]], capture_output=True, text=True, timeout=15)
            return f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"

    if name == "install_package":
        try:
            sandbox = get_sandbox()
            sandbox.run_code(f"import subprocess; subprocess.run(['pip', 'install', '{args['package']}'])")
            return f"Installed {args['package']}"
        except Exception as e:
            return f"Install failed: {e}"

    if name == "web_search":
        from skills.web_search import search
        return search(args["query"])

    return f"Unknown tool: {name}"


def run_coding_agent(task: str) -> str:
    messages = [{"role": "user", "content": task}]

    for iteration in range(20):
        response = client.messages.create(
            model="claude-opus-4-6",
            max_tokens=8192,
            system=SYSTEM_PROMPT,
            tools=tools,
            messages=messages,
        )
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason == "end_turn":
            return next((b.text for b in response.content if hasattr(b, "text")), "")

        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                print(f"  [{block.name}]")
                result = handle_tool(block.name, block.input)
                print(f"  → {result[:200]}..." if len(result) > 200 else f"  → {result}")
                tool_results.append({"type": "tool_result", "tool_use_id": block.id, "content": result})

        messages.append({"role": "user", "content": tool_results})

    return "Max iterations reached."


if __name__ == "__main__":
    import sys
    task = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else (
        "Write a Python function that fetches the top 10 GitHub repositories by stars "
        "for a given programming language using the GitHub API. Include error handling and tests."
    )
    print(f"Task: {task}\n{'='*60}")
    result = run_coding_agent(task)
    print("\nFinal Output:\n" + "="*60)
    print(result)
