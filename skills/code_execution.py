"""
Code Execution Skill — sandboxed Python execution via E2B.

E2B provides cloud-based, isolated sandboxes. Always use a sandbox in production
— never run untrusted agent-generated code with raw subprocess.
"""
import os
from dataclasses import dataclass


@dataclass
class ExecutionResult:
    stdout: str
    stderr: str
    exit_code: int
    success: bool


def run_code_e2b(code: str, timeout: int = 30) -> ExecutionResult:
    """
    Execute Python code in an E2B cloud sandbox.
    Secure, isolated, no local risk.
    """
    from e2b_code_interpreter import Sandbox
    with Sandbox(api_key=os.environ["E2B_API_KEY"]) as sandbox:
        execution = sandbox.run_code(code, timeout=timeout)
        return ExecutionResult(
            stdout="\n".join(str(r) for r in execution.results) if execution.results else "",
            stderr=execution.error.value if execution.error else "",
            exit_code=0 if not execution.error else 1,
            success=not execution.error,
        )


def run_code_local(code: str, timeout: int = 10) -> ExecutionResult:
    """
    Execute Python code locally using subprocess.
    Only use for trusted, internal code — NOT for agent-generated code.
    """
    import subprocess
    result = subprocess.run(
        ["python3", "-c", code],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    return ExecutionResult(
        stdout=result.stdout,
        stderr=result.stderr,
        exit_code=result.returncode,
        success=result.returncode == 0,
    )


def run_code(code: str, sandbox: bool = True, timeout: int = 30) -> str:
    """
    Unified interface — returns formatted string for agent use.
    sandbox=True uses E2B (production). sandbox=False uses local subprocess (dev only).
    """
    result = run_code_e2b(code, timeout) if sandbox else run_code_local(code, timeout)
    output = []
    if result.stdout:
        output.append(f"Output:\n{result.stdout}")
    if result.stderr:
        output.append(f"Error:\n{result.stderr}")
    if not output:
        output.append("(no output)")
    return "\n".join(output)
