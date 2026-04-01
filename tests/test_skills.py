"""
Basic tests for agent skills.
Run: pytest tests/
"""
import pytest
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))


# ── Memory tests ──────────────────────────────────────────────────────────────
class TestShortTermMemory:
    def setup_method(self):
        from skills.memory import ShortTermMemory
        self.mem = ShortTermMemory()

    def test_remember_and_recall(self):
        self.mem.remember("name", "Alice")
        assert self.mem.recall("name") == "Alice"

    def test_recall_default(self):
        assert self.mem.recall("nonexistent", "default") == "default"

    def test_message_history(self):
        self.mem.add_message("user", "Hello")
        self.mem.add_message("assistant", "Hi there!")
        history = self.mem.get_history()
        assert len(history) == 2
        assert history[0]["role"] == "user"
        assert history[1]["role"] == "assistant"

    def test_clear(self):
        self.mem.remember("key", "value")
        self.mem.add_message("user", "test")
        self.mem.clear()
        assert self.mem.recall("key") is None
        assert self.mem.get_history() == []


# ── Code execution tests ─────────────────────────────────────────────────────
class TestCodeExecution:
    def test_local_execution_success(self):
        from skills.code_execution import run_code_local
        result = run_code_local("print('hello world')")
        assert result.success
        assert "hello world" in result.stdout

    def test_local_execution_error(self):
        from skills.code_execution import run_code_local
        result = run_code_local("raise ValueError('test error')")
        assert not result.success
        assert "ValueError" in result.stderr

    def test_run_code_wrapper(self):
        from skills.code_execution import run_code
        output = run_code("print(1 + 1)", sandbox=False)
        assert "2" in output


# ── Config tests ──────────────────────────────────────────────────────────────
class TestModelConfig:
    def test_model_registry(self):
        from config.models import MODELS, DEFAULT_REASONING_MODEL
        assert DEFAULT_REASONING_MODEL in MODELS
        model = MODELS[DEFAULT_REASONING_MODEL]
        assert model.supports_tool_use
        assert model.context_window >= 100_000

    def test_all_models_have_required_fields(self):
        from config.models import MODELS
        for name, config in MODELS.items():
            assert config.model_id, f"{name} missing model_id"
            assert config.provider, f"{name} missing provider"
            assert config.context_window > 0, f"{name} has invalid context_window"
