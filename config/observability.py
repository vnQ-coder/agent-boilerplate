"""
Observability — trace every agent run with Langfuse.

Langfuse is the leading open-source LLM observability platform (2026).
Tracks: latency, token usage, cost, errors, user feedback.
"""
import os
from functools import wraps
from typing import Any, Callable
from dotenv import load_dotenv

load_dotenv()


def get_langfuse():
    """Get a configured Langfuse client."""
    from langfuse import Langfuse
    return Langfuse(
        public_key=os.environ.get("LANGFUSE_PUBLIC_KEY", ""),
        secret_key=os.environ.get("LANGFUSE_SECRET_KEY", ""),
        host="https://cloud.langfuse.com",
    )


def traced(name: str = None, metadata: dict = None):
    """
    Decorator to trace any agent function with Langfuse.

    Usage:
        @traced(name="research-agent")
        def run_agent(query: str) -> str:
            ...
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            try:
                langfuse = get_langfuse()
                trace = langfuse.trace(
                    name=name or func.__name__,
                    metadata=metadata or {},
                    input={"args": str(args)[:500], "kwargs": str(kwargs)[:500]},
                )
                try:
                    result = func(*args, **kwargs)
                    trace.update(output=str(result)[:1000], level="DEFAULT")
                    langfuse.flush()
                    return result
                except Exception as e:
                    trace.update(output=str(e), level="ERROR")
                    langfuse.flush()
                    raise
            except ImportError:
                # Langfuse not installed — run without tracing
                return func(*args, **kwargs)
        return wrapper
    return decorator


def log_generation(trace_id: str, model: str, prompt: str, completion: str,
                   input_tokens: int = 0, output_tokens: int = 0):
    """Log a single LLM generation to Langfuse."""
    try:
        langfuse = get_langfuse()
        langfuse.generation(
            trace_id=trace_id,
            model=model,
            input=prompt,
            output=completion,
            usage={"input": input_tokens, "output": output_tokens},
        )
        langfuse.flush()
    except Exception:
        pass  # Never let observability break the agent


# ── Structured logging ────────────────────────────────────────────────────────
def get_logger(name: str):
    """Get a structured logger using structlog."""
    try:
        import structlog
        return structlog.get_logger(name)
    except ImportError:
        import logging
        return logging.getLogger(name)
