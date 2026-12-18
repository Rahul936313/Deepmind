"""Run reviewed Python in a short-lived local directory."""

from __future__ import annotations

import os
import subprocess
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path

from deepmind_autopilot.labs.safety import scan_code
from deepmind_autopilot.utils.errors import ConfirmationRequired

_OUTPUT_LIMIT = 20000
_ENV_ALLOW = {
    "PATH",
    "SYSTEMROOT",
    "WINDIR",
    "COMSPEC",
    "PATHEXT",
    "TEMP",
    "TMP",
    "USERPROFILE",
    "HOMEDRIVE",
    "HOMEPATH",
    "LOCALAPPDATA",
    "APPDATA",
    "PROGRAMFILES",
    "PROGRAMFILES(X86)",
    "PROGRAMDATA",
}


@dataclass(frozen=True)
class ExecutionResult:
    returncode: int
    stdout: str
    stderr: str
    timed_out: bool
    sandbox: str


def execute_python(
    code: str,
    *,
    sandbox: Path,
    timeout: int,
    confirm: bool,
) -> ExecutionResult:
    if not confirm:
        raise ConfirmationRequired("Local execution waits for your confirmation")
    scan_code(code)
    run_dir = sandbox / f"run-{uuid.uuid4().hex[:8]}"
    run_dir.mkdir(parents=True, exist_ok=True)
    script = run_dir / "snippet.py"
    script.write_text(code, encoding="utf-8")
    command = [sys.executable, "-m", "deepmind_autopilot.labs.runner", str(script)]
    try:
        completed = subprocess.run(
            command,
            cwd=run_dir,
            env=_child_env(),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        return ExecutionResult(
            returncode=-1,
            stdout=_clip(exc.stdout),
            stderr=_clip(exc.stderr) or "Timed out",
            timed_out=True,
            sandbox=str(run_dir),
        )
    return ExecutionResult(
        returncode=completed.returncode,
        stdout=_clip(completed.stdout),
        stderr=_clip(completed.stderr),
        timed_out=False,
        sandbox=str(run_dir),
    )


def _child_env() -> dict[str, str]:
    env = {key: value for key, value in os.environ.items() if key in _ENV_ALLOW}
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONNOUSERSITE"] = "1"
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2])
    return env


def _clip(value: str | bytes | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        text = value.decode("utf-8", errors="replace")
    else:
        text = value
    if len(text) > _OUTPUT_LIMIT:
        return text[:_OUTPUT_LIMIT] + "\n[output truncated]"
    return text
