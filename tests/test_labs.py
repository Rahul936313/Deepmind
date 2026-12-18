"""Local lab splitting, safety checks, notebooks, and confirmed execution."""

from pathlib import Path

import pytest

from deepmind_autopilot.labs.executor import ExecutionResult, execute_python
from deepmind_autopilot.labs.notebook_io import append_study_cells, read_cells
from deepmind_autopilot.labs.safety import scan_code
from deepmind_autopilot.labs.splitter import split_instructions
from deepmind_autopilot.labs.validator import validate_execution
from deepmind_autopilot.utils.errors import ConfirmationRequired, UnsafeCodeError


def test_instructions_split_without_an_api():
    drafts = split_instructions("Task 1: Load the text\nRead the file.\n\nTask 2: Count tokens\nPrint the count.\n")
    assert [draft.title for draft in drafts] == ["Task 1: Load the text", "Task 2: Count tokens"]
    assert split_instructions("   ") == []


def test_safety_scan_blocks_network_and_deletion():
    scan_code("print('hello-lab')")
    with pytest.raises(UnsafeCodeError):
        scan_code("import socket\nprint('no')")
    with pytest.raises(UnsafeCodeError):
        scan_code("import os\nos.remove('notes.txt')")


def test_execution_requires_confirmation(tmp_path):
    with pytest.raises(ConfirmationRequired):
        execute_python("print('hello-lab')", sandbox=tmp_path, timeout=10, confirm=False)


def test_confirmed_run_matches_expected_output(tmp_path):
    result = execute_python("print('hello-lab')", sandbox=tmp_path, timeout=20, confirm=True)
    validation = validate_execution(result, ["hello-lab"])
    assert result.returncode == 0
    assert validation.passed is True
    missed = validate_execution(result, ["missing-token"])
    assert missed.passed is False
    timed = validate_execution(ExecutionResult(-1, "", "Timed out", True, str(tmp_path)), [])
    assert timed.passed is False


def test_notebook_roundtrip(tmp_path: Path):
    path = tmp_path / "notes" / "study.ipynb"
    append_study_cells(path, "Task 1", "Print a greeting.", "print('hello-lab')")
    cells = read_cells(path)
    assert cells[0]["cell_type"] == "markdown"
    assert "Task 1" in cells[0]["source"]
    assert cells[1]["source"] == "print('hello-lab')"
