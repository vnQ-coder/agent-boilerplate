"""
Centralized model registry — swap models without touching agent code.
"""
from enum import Enum
from dataclasses import dataclass


class Provider(str, Enum):
    ANTHROPIC = "anthropic"
    OPENAI = "openai"
    GOOGLE = "google"


@dataclass
class ModelConfig:
    model_id: str
    provider: Provider
    context_window: int
    supports_tool_use: bool = True
    supports_vision: bool = False


MODELS = {
    # ── Anthropic ─────────────────────────────────────────────────────────────
    "claude-opus-4-6": ModelConfig(
        model_id="claude-opus-4-6",
        provider=Provider.ANTHROPIC,
        context_window=200_000,
        supports_tool_use=True,
        supports_vision=True,
    ),
    "claude-sonnet-4-6": ModelConfig(
        model_id="claude-sonnet-4-6",
        provider=Provider.ANTHROPIC,
        context_window=200_000,
        supports_tool_use=True,
        supports_vision=True,
    ),
    "claude-haiku-4-5": ModelConfig(
        model_id="claude-haiku-4-5-20251001",
        provider=Provider.ANTHROPIC,
        context_window=200_000,
        supports_tool_use=True,
        supports_vision=True,
    ),
    # ── OpenAI ────────────────────────────────────────────────────────────────
    "gpt-4o": ModelConfig(
        model_id="gpt-4o",
        provider=Provider.OPENAI,
        context_window=128_000,
        supports_tool_use=True,
        supports_vision=True,
    ),
    "gpt-4o-mini": ModelConfig(
        model_id="gpt-4o-mini",
        provider=Provider.OPENAI,
        context_window=128_000,
        supports_tool_use=True,
        supports_vision=True,
    ),
    # ── Google ────────────────────────────────────────────────────────────────
    "gemini-2-pro": ModelConfig(
        model_id="gemini-2.0-pro",
        provider=Provider.GOOGLE,
        context_window=1_000_000,
        supports_tool_use=True,
        supports_vision=True,
    ),
}

# Default model for each tier
DEFAULT_REASONING_MODEL = "claude-opus-4-6"   # complex, long-horizon tasks
DEFAULT_FAST_MODEL = "claude-sonnet-4-6"       # balanced speed/quality
DEFAULT_CHEAP_MODEL = "claude-haiku-4-5"       # high-volume, low-cost
