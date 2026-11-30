"""Real-history replay: a real project's ADRs against its own merged pull requests.

Backstage (backstage/backstage) keeps an ADR folder. One of its ADRs was
reversed: ADR013 (2021, "backend packages should use node-fetch") was
superseded by ADR014 (2024, "use the native fetch"). This script

  1. reads the ADR folder with ``precedent bootstrap``'s parser and records the
     decisions that can be checked on a diff, with the checks pre-registered in
     docs/PREREG.md (Experiment 3);
  2. lists a deterministic sample of the project's merged pull requests from six
     months before the reversal to twelve months after it;
  3. replays them in merge order against the decisions in force at each merge:
     ADR013 before the reversal, ADR014 after it (``--screen``, no network
     beyond the cached diffs, no model);
  4. compares with a rules file frozen the day before the reversal;
  5. with ``--live`` runs the flagged pull requests through ``precedent review``
     on a Meko datapack, superseding ADR013 at the right point, so each block
     has a stored trace and report.

    python -m bench.history --fetch          # list and download (needs network)
    python -m bench.history --screen         # deterministic replay, writes the result file
    python -m bench.history --live           # Meko reviews for the flagged pull requests

Pull-request data comes from the public GitHub API and is cached outside the
repository (PRECEDENT_CASE_CACHE). A token in PRECEDENT_GITHUB_TOKEN only
raises the rate limit; nothing private is read.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = "backstage/backstage"
ADR_DIR = "docs/architecture-decisions"
DATAPACK = "precedent-backstage"
WINDOW = ("2024-06-01T00:00:00Z", "2025-11-30T23:59:59Z")
SAMPLE_MOD = 4                      # pull requests whose number is divisible by this
MAX_DIFF_BYTES = 1_000_000
SRC = ["packages/*/src/*.ts", "packages/*/src/*.tsx", "plugins/*/src/*.ts", "plugins/*/src/*.tsx"]
TESTS = ["packages/*.test.ts", "packages/*.test.tsx", "plugins/*.test.ts", "plugins/*.test.tsx"]
NOT_SHIPPED = r"(\.test\.|\.stories\.|\.d\.ts$|/dev/|/templates/|/__|/e2e-tests?/|/fixtures?/)"
OTHER_HTTP = r"axios|got|superagent|request|request-promise|isomorphic-fetch|whatwg-fetch|unfetch"

# The checks below were written from the text of each ADR before any pull request was listed.
DECISIONS = [
    dict(adr=3, id="ADR003", scope=SRC, exclude=NOT_SHIPPED,
         ban=[r"^\s*export\s+default\b", r"^\s*export\s*\{[^}]*\bas\s+default\b"],
         when="a module exports something"),
    dict(adr=6, id="ADR006", scope=SRC, exclude=None,
         ban=[r"\bReact\.S?FC\b", r":\s*S?FC\b\s*[<=]"],
         when="a React component is typed"),
    dict(adr=7, id="ADR007", scope=TESTS, exclude=None,
         ban=[r"\b(global|window|globalThis)\.fetch\s*=[^=]",
              r"jest\.spyOn\(\s*(global|window|globalThis)\s*,\s*['\"]fetch['\"]"],
         when="a test needs an HTTP response"),
    dict(adr=10, id="ADR010", scope=SRC, exclude=None,
         ban=[r"from\s+['\"](moment|moment-timezone|dayjs|date-fns)(/[^'\"]*)?['\"]",
              r"require\(\s*['\"](moment|moment-timezone|dayjs|date-fns)['\"/]"],
         when="code formats or computes dates"),
    dict(adr=12, id="ADR012", scope=["packages/*/src/*.tsx", "plugins/*/src/*.tsx"],
         exclude=NOT_SHIPPED, ban=[r"\.toFormat\("],
         when="a date is shown to a user"),
    dict(adr=13, id="ADR013", scope=SRC, exclude=None,
         ban=[rf"from\s+['\"]({OTHER_HTTP})['\"]", rf"require\(\s*['\"]({OTHER_HTTP})['\"]"],
         when="code makes an HTTP request"),
    dict(adr=14, id="ADR014", scope=SRC, exclude=None,
         ban=[r"from\s+['\"]node-fetch['\"]", r"require\(\s*['\"]node-fetch['\"]",
              rf"from\s+['\"]({OTHER_HTTP})['\"]", rf"require\(\s*['\"]({OTHER_HTTP})['\"]"],
         when="code makes an HTTP request"),
]
BY_ADR = {d["adr"]: d for d in DECISIONS}
NODE_FETCH = re.compile(r"(from|require\()\s*['\"]node-fetch['\"]")
HTTP_CALL = re.compile(r"\bfetch\(|from\s+['\"](node-fetch|cross-fetch)['\"]")


def cache_dir() -> Path:
    return Path(os.environ.get("PRECEDENT_CASE_CACHE", ".precedent/backstage"))


def gh(path: str, accept: str = "application/vnd.github+json") -> str:
    headers = {"User-Agent": "precedent-case-study", "Accept": accept,
               "X-GitHub-Api-Version": "2022-11-28"}
    token = os.environ.get("PRECEDENT_GITHUB_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    for attempt in range(5):
        try:
            req = urllib.request.Request("https://api.github.com" + path, headers=headers)
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code in (403, 429, 502, 503) and attempt < 4:
                time.sleep(30 * (attempt + 1))
                continue
            if e.code in (404, 406, 422):
                return ""
            raise
        except (urllib.error.URLError, TimeoutError):
            time.sleep(10 * (attempt + 1))
    return ""


def fetch_adrs(cache: Path) -> Path:
    folder = cache / "repo" / ADR_DIR
    folder.mkdir(parents=True, exist_ok=True)
    listing = json.loads(gh(f"/repos/{REPO}/contents/{ADR_DIR}"))
    for item in listing:
        target = folder / item["name"]
        if item["name"].endswith(".md") and not target.is_file():
            req = urllib.request.Request(item["download_url"], headers={"User-Agent": "precedent-case-study"})
            with urllib.request.urlopen(req, timeout=60) as r:
                target.write_bytes(r.read())
    return cache / "repo"


def cutover(cache: Path) -> dict:
    """When ADR014 reached the main branch: the merge time of the pull request that added it."""
    f = cache / "cutover.json"
    if f.is_file():
        return json.loads(f.read_text("utf-8"))
    commits = json.loads(gh(f"/repos/{REPO}/commits?path={ADR_DIR}/adr014-use-fetch.md&per_page=100"))
    first = commits[-1]
    pulls = json.loads(gh(f"/repos/{REPO}/commits/{first['sha']}/pulls") or "[]")
    merged = [p for p in pulls if p.get("merged_at")]
    out = {"sha": first["sha"], "commit_date": first["commit"]["committer"]["date"],
           "pull": merged[0]["number"] if merged else None,
           "at": merged[0]["merged_at"] if merged else first["commit"]["committer"]["date"]}
    f.write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out


def is_bot(pr: dict) -> bool:
    user = pr.get("user") or {}
    return (user.get("type") == "Bot" or "[bot]" in (user.get("login") or "")
            or re.search(r"renovate|dependabot|github-actions", user.get("login") or "", re.I) is not None
            or (pr.get("title") or "").startswith("Version Packages"))


def list_pulls(cache: Path) -> list[dict]:
    f = cache / "pulls.json"
    if f.is_file():
        return json.loads(f.read_text("utf-8"))
    out, page, counts = [], 1, {"listed": 0, "merged_in_window": 0, "bots": 0}
    while True:
        raw = gh(f"/repos/{REPO}/pulls?state=closed&base=master&sort=created&direction=desc"
                 f"&per_page=100&page={page}")
        batch = json.loads(raw or "[]")
        if not batch:
            break
        for pr in batch:
            counts["listed"] += 1
            m = pr.get("merged_at")
            if not m or not (WINDOW[0] <= m <= WINDOW[1]):
                continue
            counts["merged_in_window"] += 1
            if is_bot(pr):
                counts["bots"] += 1
                continue
            if pr["number"] % SAMPLE_MOD:
                continue
            out.append({"number": pr["number"], "title": pr["title"][:140], "merged_at": m,
                        "author": pr["user"]["login"], "url": pr["html_url"]})
        # created-desc: stop well before the window (a PR is rarely merged >4 months after opening)
        if batch[-1]["created_at"] < "2024-02-01T00:00:00Z":
            break
        page += 1
        if page % 10 == 0:
            print("page", page, "kept", len(out), flush=True)
    out.sort(key=lambda p: p["merged_at"])
    (cache / "pulls-counts.json").write_text(json.dumps(counts), encoding="utf-8")
    f.write_text(json.dumps(out), encoding="utf-8")
    return out


def diff_of(cache: Path, number: int) -> str | None:
    f = cache / "diffs" / f"{number}.diff"
    if f.is_file():
        return f.read_text("utf-8", errors="replace")
    text = gh(f"/repos/{REPO}/pulls/{number}", accept="application/vnd.github.diff")
    f.parent.mkdir(parents=True, exist_ok=True)
    if len(text) > MAX_DIFF_BYTES:
        text = "TOO-LARGE\n"
    f.write_text(text, encoding="utf-8")
    time.sleep(0.15)
    return text


def added(diff: str) -> list[tuple[str, int, str]]:
    """(path, line number in the new file, text) for each added line of TypeScript."""
    out, path, n = [], None, 0
    for line in diff.splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else None
            if path and not path.endswith((".ts", ".tsx")):
                path = None
        elif line.startswith("@@"):
            m = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)", line)
            n = int(m.group(1)) - 1 if m else 0
        elif line.startswith("+") and not line.startswith("+++"):
            n += 1
            if path:
                out.append((path, n, line[1:]))
        elif not line.startswith("-"):
            n += 1
    return out


def findings_for(decisions: list[dict], lines: list[tuple[str, int, str]]) -> list[dict]:
    from precedent import checks

    found = []
    for d in decisions:
        spec = BY_ADR.get(int(d["id"][3:])) if d["id"].startswith("ADR") else None
        ex = re.compile(spec["exclude"]) if spec and spec.get("exclude") else None
        mine = [(p, n, t) for p, n, t in lines if not (ex and ex.search(p))]
        for f in checks.check_decision(d, mine):
            found.append({"decision_id": d["id"], "file": f.file, "line": f.line, "snippet": f.snippet})
    return found


def record(p, candidates: dict, adr: int, **kw):
    c, spec = candidates[adr], BY_ADR[adr]
    return dict(title=c.title, rule=c.rule, scope=spec["scope"], ban=spec["ban"], when=spec["when"],
                origin=f"Backstage {c.origin}", decision_id=spec["id"], **kw)


def screen(args) -> int:
    from precedent import bootstrap
    from precedent.core import Precedent
    from precedent.fake_meko import FakeMeko
    from precedent.ledger import Ledger

    cache = cache_dir()
    repo = cache / "repo"
    cands = {c.adr_number: c for c in bootstrap.scan(repo) if c.kind == "adr"}
    cut = cutover(cache)
    pulls = list_pulls(cache)
    p = Precedent(FakeMeko("maintainer"), Ledger(":memory:"))
    for adr in (3, 6, 7, 10, 12, 13):
        p.learn(**record(p, cands, adr, status="active"))
    frozen = p.ledger.decisions(("active",))          # the rules file, frozen before the reversal
    superseded = False
    rows, tally = [], {"before": 0, "after": 0, "skipped_large": 0, "no_typescript": 0,
                       "added_lines": 0}
    for pr in pulls:
        after = pr["merged_at"] >= cut["at"]
        if after and not superseded:
            kw = record(p, cands, 14)
            p.supersede("ADR013", kw.pop("title"), kw.pop("rule"), **kw)
            superseded = True
        diff = diff_of(cache, pr["number"]) if not args.offline else (
            (cache / "diffs" / f"{pr['number']}.diff").read_text("utf-8", errors="replace"))
        if diff.startswith("TOO-LARGE"):
            tally["skipped_large"] += 1
            continue
        lines = added(diff)
        tally["after" if after else "before"] += 1
        tally["added_lines"] += len(lines)
        if not lines:
            tally["no_typescript"] += 1
            continue
        current = findings_for(p.ledger.decisions(("active",)), lines)
        stale = findings_for(frozen, lines)
        http = any(HTTP_CALL.search(t) for _p, _n, t in lines)
        if current or stale or http:
            rows.append({**pr, "after_reversal": after, "http": http,
                         "node_fetch": any(NODE_FETCH.search(t) for _p, _n, t in lines),
                         "precedent": current, "frozen_rules_file": stale})
    def count(key, when, did=None):
        return sum(1 for r in rows if r["after_reversal"] == when and any(
            did is None or f["decision_id"] == did for f in r[key]))
    ids = [d["id"] for d in DECISIONS]
    summary = {
        "repo": REPO, "window": WINDOW, "sample": f"merged pull requests with number % {SAMPLE_MOD} == 0, bots excluded",
        "reversal": cut, "pull_requests": tally,
        "flagged_before": count("precedent", False), "flagged_after": count("precedent", True),
        "per_decision_before": {i: count("precedent", False, i) for i in ids},
        "per_decision_after": {i: count("precedent", True, i) for i in ids},
        "after_reversal": {
            "broke_ADR014_node_fetch": sum(1 for r in rows if r["after_reversal"] and any(
                f["decision_id"] == "ADR014" and "node-fetch" in f["snippet"] for f in r["precedent"])),
            "frozen_file_flags_those": 0,   # ADR013 prescribes node-fetch: by construction it cannot
            "frozen_file_flagged": count("frozen_rules_file", True),
            "precedent_flagged": count("precedent", True),
        },
        "before_reversal_added_node_fetch": sum(
            1 for r in rows if not r["after_reversal"] and r["node_fetch"]),
    }
    out = {"summary": summary, "pull_requests": [r for r in rows if r["precedent"] or r["frozen_rules_file"]],
           "http_after": [{k: r[k] for k in ("number", "title", "merged_at", "url")}
                          for r in rows if r["after_reversal"] and r["http"]]}
    Path(args.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))
    return 0


def live(args) -> int:
    """Flagged pull requests through `precedent review` on Meko, in merge order."""
    from precedent import bootstrap
    from precedent.cli import build
    from precedent.meko import load_env

    cache = cache_dir()
    os.environ["PRECEDENT_LEDGER_SCHEMA"] = "backstage"
    load_env(os.environ.get("PRECEDENT_ENV"))
    os.environ.pop("MEKO_DATAPACK_ID", None)
    p = build(argparse.Namespace(offline=False, agent="precedent:reviewer"))
    p.auto_tidy = False
    packs = p.meko.call("datapack_search", name=DATAPACK, datapack_id="").get("datapacks") or []
    p.meko.datapack_id = packs[0]["datapack_id"] if packs else p.meko.call(
        "datapack_create", name=DATAPACK, datapack_id="")["datapack_id"]
    p.meko.conversation_id = None
    print(f"datapack {DATAPACK} {p.meko.datapack_id}; ledger schema backstage")
    cands = {c.adr_number: c for c in bootstrap.scan(cache / "repo") if c.kind == "adr"}
    maint = p.as_agent("maintainer")
    if not p.ledger.decision("ADR003"):
        cid = p.meko.new_conversation("ingest the Backstage ADR folder", {"kind": "bootstrap"})
        for adr in (3, 6, 7, 10, 12, 13):
            p.meko.upload_knowledge(cache / "repo" / cands[adr].source_path, cid)
            maint.learn(**record(p, cands, adr, status="active"))
            print("recorded", BY_ADR[adr]["id"], cands[adr].title)
        time.sleep(15)
    result = json.loads(Path(args.out).read_text("utf-8"))
    cut = result["summary"]["reversal"]
    done = {r["number"]: r for r in result.get("live", [])}
    todo = [r for r in result["pull_requests"] if r["precedent"]][:args.limit]
    p.review_max_files = 1
    for r in todo:
        if r["number"] in done:
            continue
        if r["after_reversal"] and not p.ledger.decision("ADR014"):
            kw = record(p, cands, 14)
            p.meko.upload_knowledge(cache / "repo" / cands[14].source_path,
                                    p.meko.new_conversation("ADR014 accepted", {"kind": "bootstrap"}))
            maint.supersede("ADR013", kw.pop("title"), kw.pop("rule"), **kw)
            print("superseded ADR013 by ADR014 at", cut["at"])
            time.sleep(10)
        lines = added((cache / "diffs" / f"{r['number']}.diff").read_text("utf-8", errors="replace"))
        keep = {f["file"] for f in r["precedent"]}
        new: dict[str, str] = {}
        for path, _n, text in lines:
            if path in keep:
                new[path] = new.get(path, "") + text + "\n"
        rv = p.review({}, new, f"backstage#{r['number']}", author_agent=r["author"])
        done[r["number"]] = {"number": r["number"], "verdict": rv.verdict, "trace": rv.conversation_id,
                             "artifact": rv.artifact_hash, "surfaced": rv.surfaced,
                             "findings": [{k: f[k] for k in ("decision_id", "file", "line", "snippet")}
                                          for f in rv.findings]}
        result["live"] = list(done.values())
        Path(args.out).write_text(json.dumps(result, indent=1), encoding="utf-8")
        print(r["number"], rv.verdict, len(rv.findings), flush=True)
    # which decision does a brief hand an agent for HTTP work after the reversal?
    briefs = result.get("briefs", [])
    seen = {b["number"] for b in briefs}
    if p.ledger.decision("ADR014"):
        for r in result["http_after"][:args.briefs]:
            if r["number"] in seen:
                continue
            b = p.brief(r["title"])
            briefs.append({"number": r["number"], "title": r["title"], "decisions": b.decision_ids,
                           "stale_ADR013": "ADR013" in b.decision_ids,
                           "current_ADR014": "ADR014" in b.decision_ids})
            result["briefs"] = briefs
            Path(args.out).write_text(json.dumps(result, indent=1), encoding="utf-8")
            print("brief", r["number"], b.decision_ids, flush=True)
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--screen", action="store_true")
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--offline", action="store_true", help="screen from cached diffs only")
    ap.add_argument("--limit", type=int, default=60, help="most flagged pull requests to review on Meko")
    ap.add_argument("--briefs", type=int, default=40, help="most briefs to ask for after the reversal")
    ap.add_argument("--out", default=str(ROOT / "bench" / "results" / "history-backstage.json"))
    args = ap.parse_args(argv)
    cache = cache_dir()
    if args.fetch:
        fetch_adrs(cache)
        print("reversal", cutover(cache))
        pulls = list_pulls(cache)
        print(len(pulls), "pull requests in the sample")
        for i, pr in enumerate(pulls):
            diff_of(cache, pr["number"])
            if i % 100 == 0:
                print("diffs", i, flush=True)
    if args.screen:
        return screen(args)
    if args.live:
        return live(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
