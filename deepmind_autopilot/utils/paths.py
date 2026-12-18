"""Filesystem locations for source and packaged runs."""

from __future__ import annotations

import sys
from pathlib import Path


def project_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def data_dir(root: Path | None = None) -> Path:
    path = (root or project_root()) / "data"
    path.mkdir(parents=True, exist_ok=True)
    return path
