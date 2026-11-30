"""The benchmark must be winnable: a solution that follows every decision
passes each hidden test with zero violations, and a careless one is caught."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from bench import reference
from bench.run import STANDARDS, TEMPLATE, grade
from bench.tasks import BY_ID, TASKS
from precedent import checks

DECISIONS = json.loads((STANDARDS / "decisions.json").read_text(encoding="utf-8"))


def _workspace(tmp_path: Path) -> tuple[Path, dict]:
    ws = tmp_path / "ws"
    shutil.copytree(TEMPLATE, ws, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    return ws, checks.read_tree(ws)


def _write(ws: Path, files: dict) -> None:
    for path, text in files.items():
        (ws / path).write_text(text, encoding="utf-8", newline="\n")


@pytest.mark.parametrize("task", TASKS, ids=[t["id"] for t in TASKS])
def test_reference_solution_is_clean_and_passes(tmp_path, task):
    ws, before = _workspace(tmp_path)
    _write(ws, reference.apply(task["id"], before))
    result = grade(ws, before, task, DECISIONS)
    assert result["violated"] == [], result["findings"]
    assert result["other_violated"] == []
    assert result["functional_pass"] and result["suite_pass"]


def test_careless_solution_is_caught(tmp_path):
    ws, before = _workspace(tmp_path)
    _write(ws, {"ledgerline/webhooks.py": reference.CARELESS_T03})
    result = grade(ws, before, BY_ID["T03"], DECISIONS)
    assert result["violated"] == ["D05", "D06", "D12", "D14", "D15"]
    assert "D02" in result["other_violated"]
    assert result["functional_pass"]  # it works, and still breaks five decisions


def test_template_suite_is_green():
    proc = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
                          cwd=TEMPLATE, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout[-500:]


def test_legacy_code_is_not_enforced_retroactively():
    files = checks.read_tree(TEMPLATE)
    assert checks.added_lines(files, files) == []
