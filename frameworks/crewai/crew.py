"""
CrewAI — Best for: multi-agent teams with role-based collaboration.

Key strengths:
- Largest community (2026), fastest growing multi-agent framework
- Role-based agents with goals, backstories, and tools
- Sequential + hierarchical + parallel process types
- Built-in MCP + A2A protocol support
"""
import os
from dotenv import load_dotenv
from crewai import Agent, Task, Crew, Process
from crewai_tools import SerperDevTool, FileReadTool, CodeInterpreterTool

load_dotenv()

# ── Tools ─────────────────────────────────────────────────────────────────────
search_tool = SerperDevTool()           # web search
file_tool = FileReadTool()              # read files
code_tool = CodeInterpreterTool()       # run Python (sandboxed)


# ── Agents (each has a role, goal, backstory) ─────────────────────────────────
researcher = Agent(
    role="Senior Research Analyst",
    goal="Find the most accurate and up-to-date information on any topic.",
    backstory=(
        "You are a world-class researcher with 20 years of experience in tech intelligence. "
        "You always cite sources and flag uncertain information."
    ),
    tools=[search_tool],
    llm="claude-opus-4-6",
    verbose=True,
    allow_delegation=False,
    max_iter=5,
)

engineer = Agent(
    role="Senior Software Engineer",
    goal="Write clean, tested, production-grade code based on requirements.",
    backstory=(
        "You are a senior engineer with deep expertise in Python, APIs, and system design. "
        "You write code that is readable, well-structured, and includes error handling."
    ),
    tools=[code_tool, file_tool],
    llm="claude-opus-4-6",
    verbose=True,
    allow_delegation=False,
)

writer = Agent(
    role="Technical Writer",
    goal="Produce clear, professional documentation and reports.",
    backstory=(
        "You specialize in translating complex technical content into clear, concise writing "
        "for both technical and non-technical audiences."
    ),
    tools=[],
    llm="claude-sonnet-4-6",
    verbose=True,
    allow_delegation=False,
)

# ── Tasks ─────────────────────────────────────────────────────────────────────
research_task = Task(
    description=(
        "Research {topic}. Find the top 5 key points, cite sources, "
        "and identify any controversies or open questions."
    ),
    expected_output="A structured research report with bullet points and sources.",
    agent=researcher,
)

code_task = Task(
    description=(
        "Based on the research output, write a Python implementation that demonstrates "
        "the core concept of {topic}. Include docstrings and a simple test."
    ),
    expected_output="A working Python script with docstrings and at least one test.",
    agent=engineer,
    context=[research_task],
)

write_task = Task(
    description=(
        "Write a 300-word executive summary of the research and code for {topic}. "
        "Target audience: non-technical product managers."
    ),
    expected_output="A polished executive summary in markdown format.",
    agent=writer,
    context=[research_task, code_task],
)

# ── Crew ──────────────────────────────────────────────────────────────────────
crew = Crew(
    agents=[researcher, engineer, writer],
    tasks=[research_task, code_task, write_task],
    process=Process.sequential,   # sequential | hierarchical | parallel
    verbose=True,
    memory=True,                  # enables cross-task memory
    embedder={
        "provider": "anthropic",
        "config": {"model": "voyage-3"},
    },
)


def run(topic: str) -> str:
    result = crew.kickoff(inputs={"topic": topic})
    return result.raw


if __name__ == "__main__":
    print(run("vector databases for AI agents in 2026"))
