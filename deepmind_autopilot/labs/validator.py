"""Check sandbox results against expected snippets."""

from __future__ import annotations

from dataclasses import dataclass

from deepmind_autopilot.labs.executor import ExecutionResult


@dataclass(frozen=True)
class Validation:
    passed: bool
    message: str


def validate_execution(result: ExecutionResult, expected: list[str] | None = None) -> Validation:
    expected = expected or []
    if result.timed_out:
        return Validation(False, "The sandbox timed out before the snippet finished")
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip() or f"Process exited with {result.returncode}"
        return Validation(False, detail[:800])
    missing = [item for item in expected if item not in result.stdout]
    if missing:
        return Validation(False, "Missing expected output: " + ", ".join(missing))
    if expected:
        return Validation(True, "Local output matched the checks")
    return Validation(True, "The snippet finished with exit code 0")
