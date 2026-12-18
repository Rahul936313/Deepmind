"""Subprocess entry that installs import restrictions, then runs one file."""

from __future__ import annotations

import builtins
import os
import sys


BANNED = {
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


def install_hooks() -> None:
    real_import = builtins.__import__

    def guarded_import(name, globals=None, locals=None, fromlist=(), level=0):
        root = name.split(".", 1)[0]
        if root in BANNED or name in BANNED:
            raise ImportError(f"blocked import: {name}")
        return real_import(name, globals, locals, fromlist, level)

    builtins.__import__ = guarded_import
    for name in ("system", "popen", "remove", "unlink", "kill", "chdir"):
        if hasattr(os, name):
            setattr(os, name, _blocked)
    for prefix in ("exec", "spawn"):
        for name in dir(os):
            if name.startswith(prefix):
                setattr(os, name, _blocked)
    builtins.eval = _blocked
    builtins.exec = _blocked
    builtins.compile = _blocked


def _blocked(*_args, **_kwargs):
    raise PermissionError("blocked by DeepMind Autopilot sandbox")


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: runner.py snippet.py")
    real_exec = builtins.exec
    path = sys.argv[1]
    with open(path, encoding="utf-8") as handle:
        source = handle.read()
    compiled = compile(source, path, "exec")
    install_hooks()
    globals_dict = {"__name__": "__main__", "__file__": path}
    real_exec(compiled, globals_dict, globals_dict)


if __name__ == "__main__":
    main()
