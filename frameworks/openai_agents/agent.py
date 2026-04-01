"""
OpenAI Agents SDK — Best for: fastest path from zero to working agent.

Key strengths:
- Minimal boilerplate (<20 lines for a working agent)
- Clean handoff pattern between agents
- Built-in guardrails
- Tracing out of the box
"""
import os
from dotenv import load_dotenv
from agents import Agent, Runner, function_tool, handoff, InputGuardrail, GuardrailFunctionOutput
from pydantic import BaseModel

load_dotenv()

os.environ["OPENAI_API_KEY"] = os.environ.get("OPENAI_API_KEY", "")


# ── Tools ─────────────────────────────────────────────────────────────────────
@function_tool
def web_search(query: str) -> str:
    """Search the web for current information."""
    # Wire up Tavily, Brave, or Serper here
    return f"[Search results for '{query}']"


@function_tool
def calculator(expression: str) -> float:
    """Evaluate a math expression."""
    return eval(expression, {"__builtins__": {}}, {})


@function_tool
def get_weather(city: str) -> str:
    """Get current weather for a city."""
    # Wire up OpenWeather / Tomorrow.io here
    return f"The weather in {city} is sunny and 72°F."


# ── Guardrail ─────────────────────────────────────────────────────────────────
class SafetyCheck(BaseModel):
    is_safe: bool
    reason: str


safety_agent = Agent(
    name="Safety Checker",
    instructions="Check if the user's message is safe and appropriate. Flag anything harmful.",
    output_type=SafetyCheck,
)


async def safety_guardrail(ctx, agent, input_data) -> GuardrailFunctionOutput:
    result = await Runner.run(safety_agent, input_data, context=ctx.context)
    check = result.final_output
    return GuardrailFunctionOutput(output_info=check, tripwire_triggered=not check.is_safe)


# ── Specialized agents with handoffs ─────────────────────────────────────────
research_agent = Agent(
    name="Research Agent",
    instructions=(
        "You are a research specialist. Use web_search to find accurate information. "
        "Always cite your sources. Hand off to the writer agent when you have enough info."
    ),
    tools=[web_search],
    model="gpt-4o",
)

math_agent = Agent(
    name="Math Agent",
    instructions="You solve mathematical problems. Use the calculator tool for computations.",
    tools=[calculator],
    model="gpt-4o",
)

triage_agent = Agent(
    name="Triage Agent",
    instructions=(
        "You are a triage agent. Route the user's request to the appropriate specialist:\n"
        "- Research questions → Research Agent\n"
        "- Math problems → Math Agent\n"
        "- General questions → answer directly"
    ),
    handoffs=[
        handoff(research_agent),
        handoff(math_agent),
    ],
    tools=[web_search, calculator],
    input_guardrails=[InputGuardrail(guardrail_function=safety_guardrail)],
    model="gpt-4o",
)


# ── Runner ────────────────────────────────────────────────────────────────────
async def run_agent(user_message: str) -> str:
    result = await Runner.run(triage_agent, user_message)
    return result.final_output


if __name__ == "__main__":
    import asyncio
    result = asyncio.run(run_agent("What are the top 3 Python web frameworks in 2026?"))
    print(result)
