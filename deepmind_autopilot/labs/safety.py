"""Reject local code that could leave the sandbox or touch the network."""

from __future__ import annotations

import re

from deepmind_autopilot.utils.errors import UnsafeCodeError

_BANNED_IMPORTS = {
    "subprocess",
    "socket",
    "ctypes",
    "shutil",
    "requests",
    "urllib",
    "http",
    "ftplib",
    "smtplib",
    "webbrowser",
    "multiprocessing",
    "asyncio",
    "pickle",
    "shelve",
    "ssl",
    "telnetlib",
    "xmlrpc",
    "importlib",
    "winreg",
    "pty",
    "pexpect",
}

_BANNED_CALLS = (
    "os.system",
    "os.popen",
    "os.exec",
    "os.spawn",
    "os.remove",
    "os.unlink",
    "os.kill",
    "os.chdir",
    "eval(",
    "exec(",
    "compile(",
    "__import__",
    "shutil.",
    "subprocess.",
    "socket.",
    "pathlib.Path.unlink",
    ".unlink(",
    ".rmtree(",
)

_IMPORT_RE = re.compile(
    r"^\s*(?:import|from)\s+([a-zA-Z0-9_\.]+)",
    re.MULTILINE,
)


def scan_code(code: str) -> None:
    if not code or not code.strip():
        raise UnsafeCodeError("There is no code to run")
    if "../" in code or "..\\" in code:
        raise UnsafeCodeError("Path traversal is blocked")
    for match in _IMPORT_RE.finditer(code):
        root = match.group(1).split(".", 1)[0]
        if root in _BANNED_IMPORTS:
            raise UnsafeCodeError(f"Import is blocked in the local sandbox: {root}")
    lowered = code.lower()
    for token in _BANNED_CALLS:
        if token.lower() in lowered:
            raise UnsafeCodeError(f"Blocked operation: {token.rstrip('(')}")
