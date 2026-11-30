"""The real-history replay: decisions in force at each merge, and a frozen rules file."""
import argparse
import json

from bench import history

DIFF = """diff --git a/plugins/x/src/service/client.ts b/plugins/x/src/service/client.ts
--- a/plugins/x/src/service/client.ts
+++ b/plugins/x/src/service/client.ts
@@ -10,2 +10,4 @@ import { a } from 'a';
 const keep = 1;
+import fetch from 'node-fetch';
+const r = await fetch(url);
 const other = 2;
diff --git a/README.md b/README.md
--- a/README.md
+++ b/README.md
@@ -1 +1,2 @@
+import fetch from 'node-fetch';
"""


def _cache(tmp_path, monkeypatch):
    adrs = tmp_path / "repo" / "docs" / "architecture-decisions"
    adrs.mkdir(parents=True)
    for n in (3, 6, 7, 10, 12, 13, 14):
        note = "This ADR has been superseded by [ADR014](./adr014-x.md).\n\n" if n == 13 else ""
        (adrs / f"adr{n:03d}-rule-{n}.md").write_text(
            f"---\ntitle: 'ADR{n:03d}: Rule number {n}'\n---\n\n{note}## Decision\n\n"
            f"We must follow rule {n}.\n", encoding="utf-8")
    (tmp_path / "cutover.json").write_text(json.dumps({"at": "2024-12-01T00:00:00Z"}), "utf-8")
    pulls = [{"number": 4, "title": "before", "merged_at": "2024-11-01T00:00:00Z", "author": "a", "url": "u4"},
             {"number": 8, "title": "after", "merged_at": "2025-01-01T00:00:00Z", "author": "b", "url": "u8"}]
    (tmp_path / "pulls.json").write_text(json.dumps(pulls), "utf-8")
    (tmp_path / "diffs").mkdir()
    for pr in pulls:
        (tmp_path / "diffs" / f"{pr['number']}.diff").write_text(DIFF, "utf-8")
    monkeypatch.setenv("PRECEDENT_CASE_CACHE", str(tmp_path))


def test_added_lines_keep_new_file_line_numbers_and_skip_other_files():
    lines = history.added(DIFF)
    assert lines == [("plugins/x/src/service/client.ts", 11, "import fetch from 'node-fetch';"),
                     ("plugins/x/src/service/client.ts", 12, "const r = await fetch(url);")]


def test_the_same_change_is_fine_before_the_reversal_and_blocked_after(tmp_path, monkeypatch, capsys):
    _cache(tmp_path, monkeypatch)
    out = tmp_path / "out.json"
    assert history.screen(argparse.Namespace(offline=True, out=str(out))) == 0
    capsys.readouterr()
    result = json.loads(out.read_text("utf-8"))
    s = result["summary"]
    assert s["flagged_before"] == 0 and s["flagged_after"] == 1
    assert s["before_reversal_added_node_fetch"] == 1
    assert s["after_reversal"]["broke_ADR014_node_fetch"] == 1
    assert s["after_reversal"]["frozen_file_flagged"] == 0     # the frozen file still says node-fetch
    flagged = result["pull_requests"]
    assert [r["number"] for r in flagged] == [8]
    assert flagged[0]["precedent"][0]["decision_id"] == "ADR014" and flagged[0]["precedent"][0]["line"] == 11
