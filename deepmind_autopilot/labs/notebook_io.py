"""Read and append Jupyter notebook cells."""

from __future__ import annotations

from pathlib import Path

import nbformat
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook


def read_cells(path: Path) -> list[dict[str, str]]:
    notebook = _load(path)
    cells: list[dict[str, str]] = []
    for cell in notebook.cells:
        source = cell.source if isinstance(cell.source, str) else "".join(cell.source)
        cells.append({"cell_type": cell.cell_type, "source": source})
    return cells


def markdown_text(path: Path, limit: int = 4000) -> str:
    if not path.exists():
        return ""
    parts = [cell["source"] for cell in read_cells(path) if cell["cell_type"] == "markdown"]
    return "\n\n".join(parts)[:limit]


def append_study_cells(path: Path, title: str, explanation: str, code: str) -> Path:
    notebook = _load(path)
    notebook.cells.append(new_markdown_cell(f"### {title}\n\n{explanation}".strip()))
    if code.strip():
        notebook.cells.append(new_code_cell(code))
    path.parent.mkdir(parents=True, exist_ok=True)
    nbformat.write(notebook, path)
    return path


def _load(path: Path):
    if path.exists():
        return nbformat.read(path, as_version=4)
    return new_notebook()
