"""Precedent on a real project with real written rules: Django.

Django's contributor documentation states coding rules that its linters do
not enforce (which assert methods tests should use, how f-strings may be
written, and so on). This script

  1. codifies five of those rules, quoted from the document, as decisions in
     a separate Meko datapack, and uploads the document itself as knowledge;
  2. runs ``precedent review`` over the most recent commits on Django's main
     branch, looking only at the lines each commit added.

No coding agent and no model are involved. Commit data comes from the public
GitHub API and is cached outside the repository.

    python -m bench.realrepo --commits 60
"""
from __future__ import annotations

import argparse
import json
import os
import re
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATAPACK = "precedent-django-style"
DOC_URL = ("https://raw.githubusercontent.com/django/django/main/docs/internals/contributing/"
           "writing-code/coding-style.txt")
SOURCE = "Django coding style (docs/internals/contributing/writing-code/coding-style.txt)"

DECISIONS = [
    dict(id="D01", title="Tests use assertRaisesMessage and assertWarnsMessage",
         rule="In tests, use assertRaisesMessage() and assertWarnsMessage() instead of "
              "assertRaises() and assertWarns() so you can check the exception or warning message.",
         scope=["tests/**/*.py"], ban=[r"\.assertRaises\(", r"\.assertWarns\("],
         when="a test checks that code raises an exception or emits a warning"),
    dict(id="D02", title="Tests use assertIs for boolean values",
         rule="Use assertIs(..., True/False) for testing boolean values, rather than assertTrue() "
              "and assertFalse(), so you can check the actual boolean value, not the truthiness "
              "of the expression.",
         scope=["tests/**/*.py"], ban=[r"\.assertTrue\(", r"\.assertFalse\("],
         when="a test asserts that a value is true or false"),
    dict(id="D03", title="f-strings use only plain variable and property access",
         rule="f-strings should use only plain variable and property access, with prior local "
              "variable assignment for more complex cases.",
         scope=["**/*.py"],
         ban=[r"""\bf["'][^"'\n]*\{[^{}\n:!]*[()\[\]][^{}\n]*\}"""],
         when="code builds a string with an f-string"),
    dict(id="D04", title="No f-strings for translatable strings",
         rule="f-strings should not be used for any string that may require translation, "
              "including error and logging messages.",
         scope=["**/*.py"],
         ban=[r"""\b(gettext|gettext_lazy|ngettext|pgettext|_)\(\s*f["']"""],
         when="code marks a string for translation"),
    dict(id="D05", title="Avoid multi-dot relative imports",
         rule="Use convenience imports whenever available, and avoid multi-dot relative imports.",
         scope=["**/*.py"], ban=[r"^\s*from\s+\.\.[\w.]*\s+import\b"],
         when="a module imports from another package of the project"),
]


def fetch(url: str, cache: Path) -> str:
    if cache.is_file():
        return cache.read_text(encoding="utf-8", errors="replace")
    req = urllib.request.Request(url, headers={"User-Agent": "precedent-case-study"})
    with urllib.request.urlopen(req, timeout=60) as r:
        text = r.read().decode("utf-8", "replace")
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(text, encoding="utf-8")
    time.sleep(1.0)
    return text


def added_by_file(diff: str) -> dict[str, str]:
    """Added lines of a unified diff, per Python file, joined as a fragment."""
    out: dict[str, list[str]] = {}
    path = None
    for line in diff.splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else None
        elif line.startswith("+") and not line.startswith("+++") and path and path.endswith(".py"):
            out.setdefault(path, []).append(line[1:])
    return {p: "\n".join(lines) + "\n" for p, lines in out.items()}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--commits", type=int, default=60)
    ap.add_argument("--cache", default=os.environ.get("PRECEDENT_CASE_CACHE", ".precedent/django"))
    ap.add_argument("--out", default=str(ROOT / "bench" / "results" / "realrepo-django.json"))
    args = ap.parse_args(argv)
    cache = Path(args.cache)
    os.environ["PRECEDENT_LEDGER_SCHEMA"] = "django"
    from precedent.cli import build
    from precedent.meko import load_env

    load_env(os.environ.get("PRECEDENT_ENV"))
    os.environ.pop("MEKO_DATAPACK_ID", None)
    p = build(argparse.Namespace(offline=False, agent="precedent:reviewer"))
    p.auto_tidy = False
    found = p.meko.call("datapack_search", name=DATAPACK, datapack_id="")
    packs = found.get("datapacks") or []
    p.meko.datapack_id = packs[0]["datapack_id"] if packs else p.meko.call(
        "datapack_create", name=DATAPACK, datapack_id="")["datapack_id"]
    p.meko.conversation_id = None
    print(f"datapack {DATAPACK} {p.meko.datapack_id}; ledger schema django")

    if not p.ledger.decision("D01"):
        doc = cache / "django-coding-style.txt"
        fetch(DOC_URL, doc)
        cid = p.meko.new_conversation("codify Django's coding style", {"kind": "seed"})
        p.meko.upload_knowledge(doc, cid)
        for d in DECISIONS:
            p.as_agent("maintainer").learn(d["title"], d["rule"], scope=d["scope"], ban=d["ban"],
                                           when=d["when"], origin=SOURCE, decision_id=d["id"],
                                           status="active")
            print("recorded", d["id"], d["title"])
        time.sleep(15)

    commits = json.loads(fetch(
        f"https://api.github.com/repos/django/django/commits?per_page={min(args.commits, 100)}",
        cache / f"commits-{args.commits}.json"))[:args.commits]
    done_path = Path(args.out)
    result = json.loads(done_path.read_text("utf-8")) if done_path.is_file() else {"commits": []}
    seen = {c["sha"] for c in result["commits"]}
    for c in commits:
        sha = c["sha"]
        if sha in seen:
            continue
        diff = fetch(f"https://github.com/django/django/commit/{sha}.diff", cache / f"{sha}.diff")
        new = added_by_file(diff)
        subject = c["commit"]["message"].splitlines()[0][:100]
        row = {"sha": sha, "subject": subject, "date": c["commit"]["author"]["date"],
               "python_files": len(new), "added_lines": sum(t.count("\n") for t in new.values()),
               "findings": [], "verdict": "no python changes"}
        if new:
            p.review_max_files = 1
            r = p.review({}, new, f"django@{sha[:10]}", author_agent="django-contributor")
            row.update(verdict=r.verdict, artifact=r.artifact_hash, trace=r.conversation_id,
                       surfaced=r.surfaced,
                       findings=[{k: f[k] for k in ("decision_id", "file", "line", "snippet")}
                                 for f in r.findings])
        result["commits"].append(row)
        done_path.write_text(json.dumps(result, indent=1), encoding="utf-8")
        print(f"{sha[:10]} {row['verdict']:<18} {len(row['findings'])} findings  {subject[:60]}",
              flush=True)
    rows = result["commits"]
    per: dict[str, int] = {}
    for r in rows:
        for f in r["findings"]:
            per[f["decision_id"]] = per.get(f["decision_id"], 0) + 1
    result["summary"] = {
        "commits": len(rows), "with_python": sum(1 for r in rows if r["python_files"]),
        "added_lines": sum(r["added_lines"] for r in rows),
        "blocked": sum(1 for r in rows if r["verdict"] == "block"),
        "findings": sum(len(r["findings"]) for r in rows), "per_decision": dict(sorted(per.items())),
        "from": rows[-1]["date"] if rows else None, "to": rows[0]["date"] if rows else None}
    done_path.write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps(result["summary"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
