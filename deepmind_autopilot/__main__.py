"""Launch the desktop application."""

from __future__ import annotations


def main() -> int:
    from deepmind_autopilot.ui.app import AutopilotApp

    app = AutopilotApp()
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
