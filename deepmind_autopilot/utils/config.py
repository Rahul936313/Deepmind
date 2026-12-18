"""Environment and persisted settings."""

from __future__ import annotations

import os
from dataclasses import dataclass, replace
from pathlib import Path

from deepmind_autopilot.utils.paths import data_dir, project_root


def load_env_file(path: Path) -> None:
    if not path.exists():
        return
    try:
        from dotenv import load_dotenv

        load_dotenv(path, override=False)
        return
    except ImportError:
        pass
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def write_env_value(path: Path, key: str, value: str) -> None:
    if not key.isidentifier():
        raise ValueError("Environment variable name is invalid")
    if "\n" in value or "\r" in value:
        raise ValueError("Environment values cannot contain newlines")
    lines: list[str] = []
    if path.exists():
        lines = path.read_text(encoding="utf-8").splitlines()
    prefix = f"{key}="
    replaced = False
    updated: list[str] = []
    for line in lines:
        if line.strip().startswith(prefix) or line.strip().startswith(f"{key} ="):
            updated.append(f"{key}={value}")
            replaced = True
        else:
            updated.append(line)
    if not replaced:
        if updated and updated[-1].strip():
            updated.append("")
        updated.append(f"{key}={value}")
    path.write_text("\n".join(updated) + "\n", encoding="utf-8")
    os.environ[key] = value


def _bool_env(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    project_root: Path
    gemini_api_key: str
    gemini_model: str
    gemini_timeout_seconds: float
    gemini_max_retries: int
    gemini_max_input_chars: int
    browser_profile_dir: Path
    browser_channel: str
    headless: bool
    database_path: Path
    sandbox_dir: Path
    screenshot_dir: Path
    log_path: Path
    labs_repo_path: Path | None
    lab_timeout_seconds: int

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key.strip())


def settings_from_env(root: Path | None = None) -> Settings:
    root = (root or project_root()).resolve()
    load_env_file(root / ".env")
    storage = data_dir(root)
    logs = root / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    repo_raw = os.environ.get("LABS_REPO_PATH", "").strip()
    timeout = float(os.environ.get("GEMINI_TIMEOUT_SECONDS", "45") or "45")
    retries = int(os.environ.get("GEMINI_MAX_RETRIES", "3") or "3")
    input_chars = int(os.environ.get("GEMINI_MAX_INPUT_CHARS", "12000") or "12000")
    lab_timeout = int(os.environ.get("LAB_TIMEOUT_SECONDS", "30") or "30")
    return Settings(
        project_root=root,
        gemini_api_key=os.environ.get("GEMINI_API_KEY", "").strip(),
        gemini_model=os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip()
        or "gemini-2.5-flash",
        gemini_timeout_seconds=max(5.0, timeout),
        gemini_max_retries=min(5, max(1, retries)),
        gemini_max_input_chars=min(50000, max(1000, input_chars)),
        browser_profile_dir=storage / "chrome-profile",
        browser_channel=os.environ.get("BROWSER_CHANNEL", "chrome").strip() or "chrome",
        headless=_bool_env("BROWSER_HEADLESS", False),
        database_path=storage / "progress.sqlite3",
        sandbox_dir=storage / "sandbox",
        screenshot_dir=storage / "screenshots",
        log_path=logs / "autopilot.log",
        labs_repo_path=Path(repo_raw).expanduser() if repo_raw else None,
        lab_timeout_seconds=min(120, max(5, lab_timeout)),
    )


def apply_overrides(settings: Settings, overrides: dict[str, str]) -> Settings:
    """Apply non-secret preferences stored in SQLite."""
    updated = settings
    model = overrides.get("gemini_model", "").strip()
    if model:
        updated = replace(updated, gemini_model=model)
    if overrides.get("gemini_timeout_seconds", "").strip():
        updated = replace(
            updated,
            gemini_timeout_seconds=max(5.0, float(overrides["gemini_timeout_seconds"])),
        )
    if overrides.get("gemini_max_retries", "").strip():
        updated = replace(
            updated,
            gemini_max_retries=min(5, max(1, int(overrides["gemini_max_retries"]))),
        )
    if overrides.get("lab_timeout_seconds", "").strip():
        updated = replace(
            updated,
            lab_timeout_seconds=min(120, max(5, int(overrides["lab_timeout_seconds"]))),
        )
    channel = overrides.get("browser_channel", "").strip()
    if channel:
        updated = replace(updated, browser_channel=channel)
    if overrides.get("browser_headless", "").strip():
        updated = replace(
            updated,
            headless=overrides["browser_headless"].strip().lower() in {"1", "true", "yes", "on"},
        )
    repo = overrides.get("labs_repo_path", "").strip()
    if "labs_repo_path" in overrides:
        updated = replace(updated, labs_repo_path=Path(repo).expanduser() if repo else None)
    return updated
