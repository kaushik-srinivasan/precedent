"""The "60 seconds on your own repository" commands exist and do what the documents say: they are read from
docs/DETAILS.md (the README links that section) and run here, offline, in an empty folder (no key, no network)."""
import json
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def readme_commands() -> list[str]:
    text = (ROOT / "docs" / "DETAILS.md").read_text("utf-8")
    own = text[text.index("\n## 60 seconds on your own repository\n"):text.index("\n## Review a change\n")]
    code = re.search(r"```bash\n(.*?)```", own, re.S).group(1).splitlines()
    assert "#60-seconds-on-your-own-repository" in (ROOT / "README.md").read_text("utf-8")
    return [c for c in (re.sub(r"\s+#.*$", "", line).strip() for line in code) if not c.startswith("cd ")]


def run(command: str, cwd: Path) -> subprocess.CompletedProcess:
    args = shlex.split(command)
    assert args[0] == "precedent", command
    env = {"PATH": "", "PYTHONPATH": str(ROOT), "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "SYSTEMROOT": "C:\\Windows"}
    return subprocess.run([sys.executable, "-m", "precedent.cli", *args[1:]], cwd=cwd, env=env, capture_output=True,
                          text=True, encoding="utf-8", timeout=120)


def test_the_readme_path_runs_offline_on_a_folder_of_adrs(tmp_path):
    install, bootstrap, learn, review, export = readme_commands()
    assert install == "pip install -e ." and (ROOT / "pyproject.toml").exists()
    for c in (bootstrap, learn, review, export):
        assert "--offline" in c, c
    # "your repository": a folder with ADRs of its own, and a change of two trees
    shutil.copytree(ROOT / "demo" / "standards" / "adr", tmp_path / "docs" / "adr")
    before, after = tmp_path / "path" / "before" / "app", tmp_path / "path" / "after" / "app"
    before.mkdir(parents=True), after.mkdir(parents=True)
    (before / "report.py").write_text("def total(a, b):\n    return a + b\n", encoding="utf-8")
    (after / "report.py").write_text("def total(a, b):\n    print(a, b)\n    return a + b\n", encoding="utf-8")

    out = run(bootstrap, tmp_path)
    assert out.returncode == 0, out.stderr[-400:]
    n_adr = len(list((tmp_path / "docs" / "adr").glob("*.md")))
    assert f"recorded {n_adr} decisions" in out.stdout, out.stdout[-300:]

    # what bootstrap records has no check, so the same review passes before a decision is given one
    first = run(review, tmp_path)
    assert first.returncode == 0 and "Verdict: **PASS**" in first.stdout, first.stdout[-400:]

    out = run(learn, tmp_path)
    assert out.returncode == 0 and re.search(r"recorded \w+ \(proposed\): No print", out.stdout), out.stdout + out.stderr[-300:]

    second = run(review, tmp_path)
    assert second.returncode == 2, (second.returncode, second.stdout[-400:])       # --strict: exit code 2 on a block
    assert "Verdict: **BLOCK**" in second.stdout and "report.py:2" in second.stdout and "print(a, b)" in second.stdout

    out = run(export, tmp_path)
    assert out.returncode == 0, out.stderr[-300:]
    rows = json.loads((tmp_path / "precedent-ledger.json").read_text("utf-8"))
    rows = rows if isinstance(rows, list) else rows["decisions"]
    assert len(rows) == n_adr + 1 and any(r["title"] == "No print" and "print" in json.dumps(r["ban"]) for r in rows)
    # the Action the README points to is in the repository and loads that snapshot
    wf = (ROOT / ".github" / "workflows" / "precedent-review.yml").read_text("utf-8")
    assert "precedent ledger import precedent-ledger.json" in wf and "precedent review" in wf
