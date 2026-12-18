"""Application entry point."""

from __future__ import annotations

import os
from deepmind_autopilot.controller import build_controller
from deepmind_autopilot.ui.app import run_app
from deepmind_autopilot.utils.paths import project_root


def main() -> int:
    root = project_root()
    controller = build_controller(root)
    pid_path = root / ".autopilot.pid"
    pid_path.write_text(str(os.getpid()), encoding="utf-8")
    try:
        run_app(controller)
    finally:
        try:
            pid_path.unlink(missing_ok=True)
        except OSError:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
