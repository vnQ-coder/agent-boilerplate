"""
Research Agent Example — end-to-end research + report generation.

Stack: Claude Opus 4.6 + Tavily Search + Firecrawl + E2B code execution
"""
import os
import asyncio
from dotenv import load_dotenv
import anthropic

load_dotenv()

client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

SYSTEM_PROMPT = """You are an expert research agent. Your job is to:
1. Search the web for relevant, up-to-date information
2. Scrape and read key articles in depth
3. Synthesize findings into a well-structured report
4. Generate any relevant visualizations or code examples

Always cite your sources. Structure your final report with:
- Executive Summary
- Key Findings (bullet points)
- Detailed Analysis
- Data/Code Examples (if relevant)
- Sources
"""

tools = [
    {
        "name": "web_search",
        "description": "Search the web for current information on any topic.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "num_results": {"type": "integer", "default": 5}
            },
            "required": ["query"]
        }
    },
    {
        "name": "scrape_url",
        "description": "Scrape a URL and return its content as clean markdown.",
        "input_schema": {
            "type": "object",
            "properties": {
                "url": {"type": "string"}
            },
            "required": ["url"]
        }
    },
    {
        "name": "run_python",
        "description": "Run Python code to process data, generate charts, or compute results.",
        "input_schema": {
            "type": "object",
            "properties": {
                "code": {"type": "string"}
            },
            "required": ["code"]
        }
    }
]


def handle_tool(name: str, args: dict) -> str:
    if name == "web_search":
        from skills.web_search import search
        return search(args["query"], provider="tavily", max_results=args.get("num_results", 5))

    if name == "scrape_url":
        from skills.browser_automation import firecrawl_scrape
        return firecrawl_scrape(args["url"])[:8000]  # cap at 8k chars

    if name == "run_python":
        from skills.code_execution import run_code
        return run_code(args["code"], sandbox=False)  # use sandbox=True in production

    return f"Unknown tool: {name}"


def run_research_agent(topic: str) -> str:
    """Run the research agent on a topic and return the final report."""
    messages = [{"role": "user", "content": f"Research this topic thoroughly: {topic}"}]

    for _ in range(15):  # max iterations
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
                print(f"[{block.name}] {str(block.input)[:100]}...")
                result = handle_tool(block.name, block.input)
                tool_results.append({"type": "tool_result", "tool_use_id": block.id, "content": result})

        messages.append({"role": "user", "content": tool_results})

    return "Max iterations reached."


if __name__ == "__main__":
    import sys
    topic = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "best AI agent frameworks in 2026"
    print(f"\nResearching: {topic}\n{'='*60}\n")
    report = run_research_agent(topic)
    print(report)
