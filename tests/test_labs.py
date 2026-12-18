from deepmind_autopilot.labs.notebook_io import append_study_cells, read_cells
from deepmind_autopilot.labs.safety import scan_code
from deepmind_autopilot.utils.errors import UnsafeCodeError


def test_safety_blocks_process_import() -> None:
    try:
        scan_code("import subprocess")
    except UnsafeCodeError:
        return
    raise AssertionError("blocked import was accepted")


def test_notebook_append(tmp_path) -> None:
    path = tmp_path / "study.ipynb"
    append_study_cells(path, "Task", "Explanation", "print('ok')")
    cells = read_cells(path)
    assert cells[-2]["cell_type"] == "markdown"
    assert cells[-1]["source"] == "print('ok')"


def test_local_execution(tmp_path) -> None:
    result = execute_python(
        "print('deepmind ok')",
        sandbox=tmp_path,
        timeout=5,
        confirm=True,
    )
    assert result.returncode == 0
    assert "deepmind ok" in result.stdout
from deepmind_autopilot.labs.executor import execute_python
