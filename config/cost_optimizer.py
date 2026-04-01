"""
Token Cost Optimizer — CTO/CEO ROI-first approach.

Core principle: Pay for intelligence, not tokens.
  - Haiku   $0.80/$4   per M  → classification, routing, extraction, summarization
  - Sonnet  $3/$15     per M  → most tasks, coding, analysis
  - Opus    $15/$75    per M  → ONLY for complex multi-step reasoning, final synthesis

Savings levers (in order of ROI):
  1. Model routing      → 5–18x cost reduction
  2. Prompt caching     → 90% reduction on repeated system prompts (cache_read=$0.30/M)
  3. Batch API          → 50% reduction for async/offline tasks
  4. Context compression → prevents unbounded context growth
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


# ── Pricing (USD per million tokens, as of 2026) ──────────────────────────────
_PRICING: dict[str, dict[str, float]] = {
    "claude-opus-4-6": {
        "input": 15.00,
        "output": 75.00,
        "cache_write": 18.75,   # 1.25× input price
        "cache_read": 1.50,     # 0.10× input price
    },
    "claude-sonnet-4-6": {
        "input": 3.00,
        "output": 15.00,
        "cache_write": 3.75,
        "cache_read": 0.30,
    },
    "claude-haiku-4-5-20251001": {
        "input": 0.80,
        "output": 4.00,
        "cache_write": 1.00,
        "cache_read": 0.08,
    },
}
# Aliases used throughout the codebase
_PRICING["claude-haiku-4-5"] = _PRICING["claude-haiku-4-5-20251001"]


class TaskComplexity(str, Enum):
    """Classify a task before picking a model — save money at routing time."""
    SIMPLE = "simple"      # extraction, classification, yes/no, formatting
    MEDIUM = "medium"      # coding, analysis, writing, multi-step tool use
    COMPLEX = "complex"    # architecture decisions, research synthesis, hard reasoning


# ── Model routing ─────────────────────────────────────────────────────────────
_COMPLEXITY_TO_MODEL: dict[TaskComplexity, str] = {
    TaskComplexity.SIMPLE:  "claude-haiku-4-5-20251001",
    TaskComplexity.MEDIUM:  "claude-sonnet-4-6",
    TaskComplexity.COMPLEX: "claude-opus-4-6",
}

# Keywords that bump complexity UP (override simple → medium or medium → complex)
_COMPLEX_KEYWORDS = frozenset({
    "architect", "design system", "trade-off", "compare frameworks",
    "production ready", "security audit", "synthesize", "comprehensive",
    "multi-step reasoning", "strategy", "refactor entire",
})
_SIMPLE_KEYWORDS = frozenset({
    "summarize", "classify", "extract", "format", "translate",
    "list", "convert", "parse", "check if", "is this", "yes or no",
    "count", "what is the", "define",
})


def route_model(task: str, *, force_complexity: TaskComplexity | None = None) -> str:
    """
    Return the cheapest model that can handle this task.

    Usage:
        model = route_model("summarize this article")          # → haiku
        model = route_model("build a full auth system")        # → opus
        model = route_model(task, force_complexity=TaskComplexity.MEDIUM)
    """
    if force_complexity:
        return _COMPLEXITY_TO_MODEL[force_complexity]

    task_lower = task.lower()

    if any(kw in task_lower for kw in _COMPLEX_KEYWORDS):
        return _COMPLEXITY_TO_MODEL[TaskComplexity.COMPLEX]

    if any(kw in task_lower for kw in _SIMPLE_KEYWORDS):
        return _COMPLEXITY_TO_MODEL[TaskComplexity.SIMPLE]

    # Default: Sonnet — good enough for 80% of work at 5× less than Opus
    return _COMPLEXITY_TO_MODEL[TaskComplexity.MEDIUM]


# ── Prompt caching helpers ────────────────────────────────────────────────────
# Anthropic caches any content block with {"cache_control": {"type": "ephemeral"}}.
# Cache read costs 90% less than cache write. Cache lifetime: 5 minutes.
# Minimum cacheable block: 1024 tokens (~750 words).
#
# ROI: a 2000-token system prompt at 1000 req/day on Sonnet:
#   Without cache: 2000 × 1000 × $3/M   = $6/day  ($180/month)
#   With cache:    2000 × $3.75/M (once) + 999 × 2000 × $0.30/M = ~$0.60/day ($18/month)
#   Savings: $162/month per system prompt — implement this FIRST.

def make_cached_system(system_prompt: str) -> list[dict]:
    """
    Wrap a system prompt so Anthropic caches it after the first call.
    Returns the `system` array format required by the API.

    Only caches if prompt >= 1024 tokens (~750 words).
    Short prompts are returned as plain string-compatible list.
    """
    word_count = len(system_prompt.split())
    if word_count < 750:
        # Below cache threshold — return without cache_control to avoid
        # paying cache_write price for something that won't benefit
        return [{"type": "text", "text": system_prompt}]

    return [
        {
            "type": "text",
            "text": system_prompt,
            "cache_control": {"type": "ephemeral"},
        }
    ]


def make_cached_messages(messages: list[dict], *, cache_last_n: int = 2) -> list[dict]:
    """
    Add cache_control to the last N user messages in a conversation.
    Useful for multi-turn agents where you want to cache growing context.

    Only call this when messages > 4 turns deep (overhead isn't worth it before that).
    """
    if len(messages) < 4:
        return messages

    result = list(messages)
    # Find last N user messages and mark them for caching
    user_indices = [i for i, m in enumerate(result) if m["role"] == "user"]
    for idx in user_indices[-cache_last_n:]:
        msg = result[idx]
        content = msg["content"]
        if isinstance(content, str):
            result[idx] = {
                **msg,
                "content": [
                    {"type": "text", "text": content, "cache_control": {"type": "ephemeral"}}
                ],
            }
    return result


# ── Context compression ───────────────────────────────────────────────────────
_MAX_CHARS_PER_AGENT_OUTPUT = 4_000   # ~1000 tokens — enough for key info
_MAX_CHARS_TOOL_RESULT = 2_000        # ~500 tokens per tool result


def compress_agent_output(text: str, max_chars: int = _MAX_CHARS_PER_AGENT_OUTPUT) -> str:
    """
    Truncate agent output passed as context to the next agent.
    Preserves the beginning (context) and end (conclusions/next-steps).
    """
    if len(text) <= max_chars:
        return text

    half = max_chars // 2
    return (
        text[:half]
        + f"\n\n[... {len(text) - max_chars} chars compressed ...]\n\n"
        + text[-half:]
    )


def compress_tool_result(result: str, max_chars: int = _MAX_CHARS_TOOL_RESULT) -> str:
    """Truncate tool results that are passed back into context."""
    if len(result) <= max_chars:
        return result
    return result[:max_chars] + f"\n[truncated — {len(result) - max_chars} chars omitted]"


def extract_summary_section(text: str) -> str:
    """
    Pull just the 'Executive Summary' or first section from structured agent output.
    Use when passing Phase 1 agent output to Phase 2 synthesis.
    """
    summary_pattern = re.compile(
        r"(?:executive summary|summary|key facts|key insights)[:\s]*(.+?)(?:\n#{1,3}|\Z)",
        re.IGNORECASE | re.DOTALL,
    )
    match = summary_pattern.search(text)
    if match:
        return match.group(1).strip()[:_MAX_CHARS_PER_AGENT_OUTPUT]
    # Fallback: first 1000 chars
    return text[:1000]


# ── Token counting ────────────────────────────────────────────────────────────
def estimate_tokens(text: str) -> int:
    """
    Rough token estimate without calling tiktoken (avoids dependency).
    Rule of thumb: 1 token ≈ 4 chars for English text.
    Use for pre-flight checks — actual billing uses server-side counts.
    """
    return len(text) // 4


def estimate_cost(
    input_tokens: int,
    output_tokens: int,
    model: str,
    *,
    cache_read_tokens: int = 0,
    cache_write_tokens: int = 0,
) -> float:
    """
    Estimate USD cost for a single API call.

    Returns: total cost in USD.
    """
    pricing = _PRICING.get(model, _PRICING["claude-sonnet-4-6"])
    regular_input = max(0, input_tokens - cache_read_tokens - cache_write_tokens)

    cost = (
        regular_input      * pricing["input"]       / 1_000_000
        + output_tokens    * pricing["output"]      / 1_000_000
        + cache_read_tokens  * pricing["cache_read"]  / 1_000_000
        + cache_write_tokens * pricing["cache_write"] / 1_000_000
    )
    return round(cost, 8)


# ── Cost tracking ─────────────────────────────────────────────────────────────
@dataclass
class CallRecord:
    model: str
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    task_label: str = ""
    timestamp: float = field(default_factory=time.time)

    @property
    def cost_usd(self) -> float:
        return estimate_cost(
            self.input_tokens,
            self.output_tokens,
            self.model,
            cache_read_tokens=self.cache_read_tokens,
            cache_write_tokens=self.cache_write_tokens,
        )


class CostTracker:
    """
    Lightweight in-process cost tracker.
    For production, emit these records to Langfuse/OpenTelemetry instead.

    Usage:
        tracker = CostTracker()
        tracker.record(response, model="claude-sonnet-4-6", task_label="research")
        print(tracker.summary())
    """

    def __init__(self) -> None:
        self._records: list[CallRecord] = []

    def record(self, response: Any, *, model: str, task_label: str = "") -> None:
        """Extract usage from an Anthropic SDK response object."""
        usage = getattr(response, "usage", None)
        if usage is None:
            return

        self._records.append(
            CallRecord(
                model=model,
                input_tokens=getattr(usage, "input_tokens", 0),
                output_tokens=getattr(usage, "output_tokens", 0),
                cache_read_tokens=getattr(usage, "cache_read_input_tokens", 0),
                cache_write_tokens=getattr(usage, "cache_creation_input_tokens", 0),
                task_label=task_label,
            )
        )

    def total_cost(self) -> float:
        return round(sum(r.cost_usd for r in self._records), 6)

    def total_tokens(self) -> dict[str, int]:
        return {
            "input": sum(r.input_tokens for r in self._records),
            "output": sum(r.output_tokens for r in self._records),
            "cache_read": sum(r.cache_read_tokens for r in self._records),
            "cache_write": sum(r.cache_write_tokens for r in self._records),
        }

    def summary(self) -> str:
        if not self._records:
            return "No API calls recorded."

        lines = ["── Cost Summary ─────────────────────────────────"]
        by_model: dict[str, list[CallRecord]] = {}
        for r in self._records:
            by_model.setdefault(r.model, []).append(r)

        for model, records in by_model.items():
            model_cost = sum(r.cost_usd for r in records)
            lines.append(f"  {model}: {len(records)} calls  ${model_cost:.6f}")

        tokens = self.total_tokens()
        lines.append(f"\n  Total input:       {tokens['input']:,} tokens")
        lines.append(f"  Total output:      {tokens['output']:,} tokens")
        lines.append(f"  Cache reads:       {tokens['cache_read']:,} tokens (cheap!)")
        lines.append(f"  Cache writes:      {tokens['cache_write']:,} tokens (one-time)")
        lines.append(f"\n  TOTAL COST:        ${self.total_cost():.6f}")
        return "\n".join(lines)

    def roi_vs_opus(self) -> str:
        """Show how much was saved vs. running everything on Opus."""
        actual = self.total_cost()
        hypothetical = sum(
            estimate_cost(r.input_tokens, r.output_tokens, "claude-opus-4-6")
            for r in self._records
        )
        saved = hypothetical - actual
        pct = (saved / hypothetical * 100) if hypothetical > 0 else 0
        return (
            f"  Actual cost:       ${actual:.6f}\n"
            f"  If all on Opus:    ${hypothetical:.6f}\n"
            f"  Saved:             ${saved:.6f} ({pct:.1f}%)"
        )


# ── Batch API helpers ─────────────────────────────────────────────────────────
# Batch API = 50% discount, async (results in ~1 hr).
# Use for: nightly reports, bulk classification, offline eval, data pipelines.
# Do NOT use for: user-facing real-time responses.

def build_batch_request(
    request_id: str,
    messages: list[dict],
    *,
    model: str,
    system: list[dict] | str | None = None,
    max_tokens: int = 1024,
) -> dict:
    """
    Build a single request object for the Messages Batch API.

    Combine multiple of these into a list and pass to:
        client.messages.batches.create(requests=[...])
    """
    params: dict[str, Any] = {
        "model": model,
        "max_tokens": max_tokens,
        "messages": messages,
    }
    if system is not None:
        params["system"] = system

    return {
        "custom_id": request_id,
        "params": params,
    }


def batch_classify(
    items: list[str],
    *,
    categories: list[str],
    model: str = "claude-haiku-4-5-20251001",
) -> list[dict]:
    """
    Build batch requests for bulk classification at Haiku prices + 50% batch discount.
    ~$0.04/M tokens effective rate.

    Returns a list of batch request objects ready for client.messages.batches.create().
    """
    category_list = ", ".join(categories)
    system = make_cached_system(
        f"Classify each item into exactly one category: {category_list}. "
        f"Reply with ONLY the category name, nothing else."
    )
    return [
        build_batch_request(
            request_id=f"classify_{i}",
            messages=[{"role": "user", "content": item}],
            model=model,
            system=system,
            max_tokens=20,  # category name only
        )
        for i, item in enumerate(items)
    ]


# ── Quick ROI cheatsheet (printed on import in dev mode) ─────────────────────
ROI_CHEATSHEET = """
╔══════════════════════════════════════════════════════════════════╗
║  Token Cost ROI Cheatsheet                                       ║
╠══════════════════════════════════════════════════════════════════╣
║  Optimization           Savings    When to apply                ║
║  ─────────────────────  ─────────  ──────────────────────────── ║
║  Route to Haiku         5–18×      Classify, extract, format     ║
║  Prompt caching         ~90%       System prompt > 1024 tokens   ║
║  Batch API              50%        Nightly reports, bulk tasks   ║
║  Context compression    20–60%     Agent-to-agent handoffs       ║
╠══════════════════════════════════════════════════════════════════╣
║  Model       Input      Output     Best for                      ║
║  ──────────  ─────────  ─────────  ──────────────────────────── ║
║  Haiku       $0.80/M    $4/M       Volume, routing, extraction   ║
║  Sonnet      $3/M       $15/M      Most tasks (default)          ║
║  Opus        $15/M      $75/M      ONLY hard multi-step reasoning ║
╚══════════════════════════════════════════════════════════════════╝
"""
