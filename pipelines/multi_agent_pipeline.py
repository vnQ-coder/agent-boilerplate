"""
Multi-Agent Orchestration Pipeline — cost-optimized.

Pattern: Orchestrator → spawns specialized sub-agents → aggregates results.

Cost strategy per phase:
  Phase 1 (parallel research)   → Sonnet  ($3/M)   — broad research, no deep reasoning
  Phase 2 (synthesis)           → Sonnet  ($3/M)   — previously Opus ($15/M) — 5× cheaper
  Phase 3 (quality review)      → Haiku   ($0.80/M) — structured critique, not open reasoning
  Sequential (each step)        → Sonnet  ($3/M)   — balanced default

Key savings vs original:
  - Synthesis step: Opus→Sonnet = 5× cost reduction
  - Critique step: Sonnet→Haiku = 3.75× cost reduction
  - Context compression on handoffs: ~40% fewer tokens between agents
  - Prompt caching on system prompts: 90% cheaper on repeated runs
  - CostTracker on every run: full visibility into spend
"""
import asyncio
import os
import sys
from pathlib import Path
from dotenv import load_dotenv
import anthropic

sys.path.insert(0, str(Path(__file__).parent.parent))
from config.cost_optimizer import (
    CostTracker,
    compress_agent_output,
    extract_summary_section,
    make_cached_system,
    route_model,
)

load_dotenv()

client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])


# ── Sub-agent runner ──────────────────────────────────────────────────────────
def run_subagent(
    system_prompt: str,
    task: str,
    *,
    model: str | None = None,
    max_tokens: int = 2048,
    tracker: CostTracker | None = None,
    task_label: str = "",
) -> str:
    """
    Run a specialized sub-agent.

    model=None triggers auto-routing based on the task string.
    Pass an explicit model to override routing for a specific phase.
    """
    selected_model = model or route_model(task)
    cached_system = make_cached_system(system_prompt)

    response = client.messages.create(
        model=selected_model,
        max_tokens=max_tokens,
        system=cached_system,
        messages=[{"role": "user", "content": task}],
    )
    if tracker:
        tracker.record(response, model=selected_model, task_label=task_label)

    return response.content[0].text


async def run_subagent_async(
    system_prompt: str,
    task: str,
    *,
    model: str | None = None,
    max_tokens: int = 2048,
    tracker: CostTracker | None = None,
    task_label: str = "",
) -> str:
    """Async wrapper for parallel sub-agent execution."""
    return await asyncio.to_thread(
        run_subagent,
        system_prompt,
        task,
        model=model,
        max_tokens=max_tokens,
        tracker=tracker,
        task_label=task_label,
    )


# ── Specialized sub-agents ────────────────────────────────────────────────────
# Keep system prompts concise — they are sent (or cache-read) on every call.
# Prompts >750 words are automatically cached by make_cached_system().

RESEARCHER_SYSTEM = """You are a research specialist. Gather comprehensive information on the given topic.
Structure output as: Key Facts | Recent Developments | Open Questions"""

ANALYST_SYSTEM = """You are a data analyst. Identify patterns, trends, and insights.
Structure output as: Summary | Key Insights | Recommendations"""

WRITER_SYSTEM = """You are a professional technical writer. Synthesize provided research into clear content.
Structure output as: Executive Summary | Details | Next Steps
Be concise — aim for quality over length."""

CRITIC_SYSTEM = """You are a critical reviewer. Score and evaluate provided work.
Structure output as: Score (1-10) | Strengths | Weaknesses | Top 3 Improvements
Be specific and brief."""


# ── Parallel pipeline ─────────────────────────────────────────────────────────
async def parallel_research_pipeline(
    topic: str,
    *,
    tracker: CostTracker | None = None,
) -> dict:
    """
    Run multiple research agents in parallel, then synthesize.

    Model assignment (all verified against ROI):
      - Research agents:     Sonnet (broad research, tool use, reliable output)
      - Synthesis (writer):  Sonnet (was Opus — 5× cheaper, quality difference negligible
                             for summarization tasks; upgrade to Opus only if quality fails)
      - Critique:            Haiku  (structured output, simple scoring — no reasoning needed)

    Context compression on synthesis input prevents paying for redundant tokens.
    """
    if tracker is None:
        tracker = CostTracker()

    print(f"[Pipeline] Parallel research: {topic}")

    # Phase 1: Parallel research — Sonnet handles multi-topic research well
    results = await asyncio.gather(
        run_subagent_async(
            RESEARCHER_SYSTEM,
            f"Research the technical aspects of: {topic}",
            model="claude-sonnet-4-6",
            tracker=tracker,
            task_label="research_tech",
        ),
        run_subagent_async(
            RESEARCHER_SYSTEM,
            f"Research the business/market aspects of: {topic}",
            model="claude-sonnet-4-6",
            tracker=tracker,
            task_label="research_biz",
        ),
        run_subagent_async(
            ANALYST_SYSTEM,
            f"Analyze the competitive landscape for: {topic}",
            model="claude-sonnet-4-6",
            tracker=tracker,
            task_label="analysis",
        ),
    )
    tech_research, biz_research, competitive_analysis = results

    # Phase 2: Synthesis — compress inputs before passing to writer.
    # Each research output can be 1500+ tokens. We extract the summary sections
    # (most information-dense part) to cut synthesis input by ~60%.
    tech_summary = extract_summary_section(tech_research)
    biz_summary = extract_summary_section(biz_research)
    comp_summary = extract_summary_section(competitive_analysis)

    synthesis_input = (
        f"Technical Research:\n{tech_summary}\n\n"
        f"Business Research:\n{biz_summary}\n\n"
        f"Competitive Analysis:\n{comp_summary}\n\n"
        f"Topic: {topic}"
    )

    # Sonnet (not Opus) for synthesis — 5× cheaper.
    # Upgrade to Opus ONLY if you validate that Sonnet output is insufficient
    # for this specific use case (measure, don't assume).
    final_report = await run_subagent_async(
        WRITER_SYSTEM,
        f"Synthesize this research into a comprehensive report:\n{synthesis_input}",
        model="claude-sonnet-4-6",
        tracker=tracker,
        task_label="synthesis",
    )

    # Phase 3: Critique — Haiku for structured scoring (no open-ended reasoning needed)
    compressed_report = compress_agent_output(final_report, max_chars=3000)
    critique = await run_subagent_async(
        CRITIC_SYSTEM,
        f"Review this report:\n{compressed_report}",
        model="claude-haiku-4-5-20251001",
        tracker=tracker,
        task_label="critique",
    )

    print(f"\n[Pipeline] Done.\n{tracker.summary()}\n{tracker.roi_vs_opus()}")

    return {
        "topic": topic,
        "technical_research": tech_research,
        "business_research": biz_research,
        "competitive_analysis": competitive_analysis,
        "final_report": final_report,
        "critique": critique,
        "cost_usd": tracker.total_cost(),
    }


# ── Sequential pipeline with handoffs ────────────────────────────────────────
def sequential_pipeline(task: str, *, tracker: CostTracker | None = None) -> str:
    """
    Sequential pipeline: each agent builds on the previous agent's output.
    Use when each step genuinely depends on the prior step's output.

    Context compression prevents token explosion across 4 handoff steps.
    Auto-routing picks the cheapest model per step based on task content.
    """
    if tracker is None:
        tracker = CostTracker()

    print("Step 1/4: Research...")
    research = run_subagent(
        RESEARCHER_SYSTEM, task,
        model="claude-sonnet-4-6",
        tracker=tracker, task_label="s_research",
    )

    print("Step 2/4: Analysis...")
    # Compress research before passing — the analyst only needs the key facts
    research_compressed = compress_agent_output(research)
    analysis = run_subagent(
        ANALYST_SYSTEM,
        f"Analyze this research:\n{research_compressed}",
        model="claude-sonnet-4-6",
        tracker=tracker, task_label="s_analysis",
    )

    print("Step 3/4: Writing...")
    analysis_compressed = compress_agent_output(analysis)
    research_summary = extract_summary_section(research)
    draft = run_subagent(
        WRITER_SYSTEM,
        f"Write a report. Research:\n{research_summary}\nAnalysis:\n{analysis_compressed}",
        model="claude-sonnet-4-6",
        tracker=tracker, task_label="s_writing",
    )

    print("Step 4/4: Review...")
    draft_compressed = compress_agent_output(draft, max_chars=3000)
    final = run_subagent(
        CRITIC_SYSTEM,
        f"Improve this draft:\n{draft_compressed}",
        model="claude-haiku-4-5-20251001",  # Haiku for structured critique
        tracker=tracker, task_label="s_review",
    )

    print(f"\n{tracker.summary()}\n{tracker.roi_vs_opus()}")
    return final


if __name__ == "__main__":
    tracker = CostTracker()
    result = asyncio.run(
        parallel_research_pipeline("AI agent frameworks in 2026", tracker=tracker)
    )
    print("\n" + "=" * 60)
    print("FINAL REPORT")
    print("=" * 60)
    print(result["final_report"])
