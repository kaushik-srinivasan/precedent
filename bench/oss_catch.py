"""One stale-rule catch on a real open-source repository, replayed offline.

backstage/backstage reversed ADR013 ("backend packages should use node-fetch") with ADR014
("Node.js code should use the native fetch") on 29 November 2024. Pull request #34294,
merged on 19 August 2026, adds a new file that imports ``node-fetch``: the old rule.

This script fetches the files of that pull request before and after it (public GitHub
API, read only, cached), records ADR013 and ADR014 as Experiment 3 registered them
(``bench.history``: same titles, rules, scopes and patterns), reverses ADR013 with
``supersede`` and runs ``Precedent.review`` on the change. Meko is the offline stand-in and
the ledger is in-memory SQLite: nothing is written to Meko and nothing is posted anywhere.
The comparison is a rules file frozen before the reversal (ADR013 still in force).

    python -m bench.oss_catch            # writes bench/results/oss-catch.json
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bench import history  # noqa: E402

OUT = ROOT / "bench" / "results" / "oss-catch.json"
REPO = history.REPO
PULL = 34294
ADR_URL = f"https://github.com/{REPO}/blob/master/docs/architecture-decisions/"
# What was searched before this pull request was picked, and the one that was set aside.
SEARCH = {
    "api": "GitHub REST API, unauthenticated, read only",
    "queries": [
        f"search/issues?q=repo:{REPO} is:pr is:merged merged:>2024-11-29 node-fetch "
        "(112 results; the 100 most relevant listed)",
        "pulls/<n>/files for 13 of those that change HTTP code, scanned for added lines that "
        "import or depend on node-fetch",
    ],
    "pull_requests_scanned": [28283, 34117, 34415, 30804, 34294, 34344, 35321, 34734, 31837,
                              33412, 32846, 31745, 30157],
    "added_a_node_fetch_import": [28283, 34294],
    "set_aside": {
        "pull": 28283, "merged_at": "2024-12-24T09:52:33Z",
        "url": f"https://github.com/{REPO}/pull/28283",
        "what": "re-adds `import fetch from 'node-fetch'` to GitlabUrlReader.ts and the GitLab "
                "catalog module's client.ts, 25 days after the reversal",
        "why_not_the_catch": "deliberate and marked: the lines carry the comment 'NOTE(freben): "
                             "Intentionally uses node-fetch because of "
                             "https://github.com/backstage/backstage/issues/28190' and the pull "
                             "request calls itself a temporary revert. It breaks ADR014 as "
                             "written, but nobody followed a stale rule by mistake. Both imports "
                             "are gone from master today.",
    },
    "not_in_the_registered_sample": "Experiment 3 sampled pull requests whose number is "
                                    "divisible by 4, merged up to 30 November 2025. 34294 is "
                                    "not divisible by 4 and was merged after that window; 28283 "
                                    "is not divisible by 4.",
}
FILES = ["plugins/kubernetes-backend/src/service/KubernetesWatcher.ts",
         "plugins/kubernetes-backend/src/service/KubernetesConnection.ts",
         "plugins/kubernetes-backend/src/service/KubernetesFetcher.ts"]


def cache() -> Path:
    d = Path(os.environ.get("PRECEDENT_OSS_CACHE", ".precedent/oss"))
    d.mkdir(parents=True, exist_ok=True)
    return d


def cached(name: str, path: str, accept: str = "application/vnd.github+json") -> str:
    f = cache() / name
    if f.is_file():
        return f.read_text(encoding="utf-8")
    text = history.gh(path, accept)
    f.write_text(text, encoding="utf-8", newline="\n")
    with (cache() / "calls.log").open("a", encoding="utf-8") as fh:
        fh.write(f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} {path}\n")
    return text


def file_at(path: str, sha: str) -> str:
    name = f"{sha[:10]}-{path.replace('/', '_')}"
    return cached(name, f"/repos/{REPO}/contents/{path}?ref={sha}", "application/vnd.github.raw")


def main(argv: list[str] | None = None) -> int:
    from precedent import bootstrap
    from precedent.core import Precedent
    from precedent.fake_meko import FakeMeko
    from precedent.ledger import Ledger

    pr = json.loads(cached(f"pull-{PULL}.json", f"/repos/{REPO}/pulls/{PULL}"))
    assert pr["merged"] and pr["base"]["ref"] == "master"
    base, merge = pr["base"]["sha"], pr["merge_commit_sha"]
    listed = json.loads(cached(f"pull-{PULL}-files.json",
                               f"/repos/{REPO}/pulls/{PULL}/files?per_page=100"))
    status = {f["filename"]: f["status"] for f in listed}
    comments = json.loads(cached(f"pull-{PULL}-comments.json",
                                 f"/repos/{REPO}/pulls/{PULL}/comments?per_page=100") or "[]")
    old, new = {}, {}
    for path in FILES:
        new[path] = file_at(path, merge)
        if status.get(path) != "added":
            old[path] = file_at(path, base)
    master = file_at(FILES[0], "master")

    adrs = history.fetch_adrs(history.cache_dir()) if not (
        history.cache_dir() / "repo").is_dir() else history.cache_dir() / "repo"
    cands = {c.adr_number: c for c in bootstrap.scan(adrs) if c.kind == "adr"}
    cut = history.cutover(history.cache_dir())
    p = Precedent(FakeMeko("maintainer"), Ledger(":memory:"))
    p.learn(**history.record(p, cands, 13, status="active"))
    frozen = p.ledger.decisions(("active",))        # a rules file frozen before the reversal
    kw = history.record(p, cands, 14)
    p.supersede("ADR013", kw.pop("title"), kw.pop("rule"), **kw)

    from precedent import checks

    added = checks.added_lines(old, new)
    frozen_findings = history.findings_for(frozen, added)
    r = p.as_agent("precedent-review").review(
        old, new, f"{REPO}#{PULL}", author_agent=pr["user"]["login"])

    def moved(f: dict) -> bool:
        """An import line that the same pull request removed from another file."""
        gone = [t.strip() for path in old for t in old[path].splitlines()
                if t.strip() not in {x.strip() for x in new.get(path, "").splitlines()}]
        return f["snippet"].strip() in gone

    findings = []
    for f in r.findings:
        text = new[f["file"]].splitlines()
        findings.append({
            "decision_id": f["decision_id"], "file": f["file"], "line": f["line"],
            "code": f["snippet"], "file_status_in_pull_request": status.get(f["file"]),
            "same_line_removed_elsewhere_in_this_pull_request": moved(f),
            "line_at_merge_commit": text[f["line"] - 1] if f["line"] <= len(text) else None,
            "url": f"https://github.com/{REPO}/blob/{merge}/{f['file']}#L{f['line']}"})
    watcher = FILES[0]
    connection = new[FILES[1]]
    result = {
        "what": "one merged change on a real open-source repository that follows a rule the "
                "project had reversed, and what `precedent review` says about it offline",
        "run_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "repository": REPO,
        "old_rule": {"id": "ADR013", "url": ADR_URL + "adr013-use-node-fetch.md",
                     "says": "Backend (node) packages should use the node-fetch package for "
                             "HTTP data fetching.",
                     "status_in_the_repository": "its title reads '[superseded]' and its first "
                                                 "note says it 'has been superseded by ADR014 "
                                                 "and no longer applies'"},
        "reversal": {"id": "ADR014", "url": ADR_URL + "adr014-use-fetch.md",
                     "says": "All code that is executed in Node.js (including backend and CLIs) "
                             "should use the native fetch for HTTP data fetching.",
                     "commit": cut.get("sha"), "commit_date": cut.get("commit_date"),
                     "pull": cut.get("pull"), "merged_at": cut.get("at"),
                     "exceptions_in_the_text": "none: the Decision section has no exception "
                                               "clause; Consequences says 'We will gradually "
                                               "transition away from third party fetch "
                                               "replacement packages such as node-fetch'"},
        "change": {"pull": PULL, "url": pr["html_url"], "title": pr["title"],
                   "author": pr["user"]["login"], "merged_at": pr["merged_at"],
                   "merged_by": (pr.get("merged_by") or {}).get("login"),
                   "merge_commit": merge, "base_commit": base,
                   "days_after_the_reversal": int((time.mktime(time.strptime(
                       pr["merged_at"], "%Y-%m-%dT%H:%M:%SZ")) - time.mktime(time.strptime(
                           cut["at"], "%Y-%m-%dT%H:%M:%SZ"))) // 86400)},
        "review": {"how": "Precedent.review on the three TypeScript files of the pull request "
                          "that mention node-fetch (before: the base commit; after: the merge "
                          "commit), with ADR013 and ADR014 recorded as in Experiment 3 "
                          "(bench/history.py) and ADR013 reversed by `supersede`. Offline "
                          "stand-in for Meko, in-memory ledger.",
                   "verdict": r.verdict, "findings": findings,
                   "superseded_decisions_met": r.resolution, "report": r.report},
        "frozen_rules_file": {"what": "the same checks with ADR013 still in force and no ADR014",
                              "findings": frozen_findings},
        "is_it_a_real_break": {
            "the_catch": {
                "file": watcher, "line": 27, "code": "import fetch from 'node-fetch';",
                "new_file_in_this_pull_request": status.get(watcher) == "added",
                "used_at": [i + 1 for i, t in enumerate(new[watcher].splitlines())
                            if re.search(r"\bawait fetch\(", t)],
                "comment_marking_it_as_intended": bool(re.search(
                    r"(?i)intentional|ADR0?14|native fetch|NOTE\(", new[watcher])),
                "still_on_master_when_checked": "from 'node-fetch'" in master,
                "review_comments_on_the_pull_request": len(comments),
                "review_comments_that_mention_node_fetch": sum(
                    "node-fetch" in (c.get("body") or "") for c in comments),
                "review_comments_that_mention_ADR014_or_the_native_fetch": sum(
                    bool(re.search(r"(?i)ADR[- ]?0?14|native fetch|global fetch|undici",
                                   c.get("body") or "")) for c in comments),
                "what_the_author_said_in_review": {
                    "url": f"https://github.com/{REPO}/pull/{PULL}#discussion_r3461931786",
                    "quote": next((re.search(r"The method makes a regular node-fetch.*?methods",
                                             c["body"], re.S).group(0) for c in comments
                                   if "The method makes a regular node-fetch" in (c.get("body") or "")),
                                  None)}},
            "reading": "New code, written 20 months after the reversal, that makes its HTTP "
                       "request with node-fetch: what ADR013 prescribed and ADR014 replaced. "
                       "ADR014 names no exception and the file carries no note that the choice "
                       "was deliberate. In review the author gives the reason: it is the HTTP "
                       "client the surrounding code already used. No review comment mentions "
                       "ADR014 or the native fetch, and a maintainer merged it.",
            "what_weakens_it": [
                "The package already used node-fetch: the same pull request moves the older "
                "`import fetch, { RequestInit, Response } from 'node-fetch'` from "
                "KubernetesFetcher.ts into the new KubernetesConnection.ts and leaves "
                "`import { Response } from 'node-fetch'` behind. Those two findings are existing "
                "code that moved, not a new use; only KubernetesWatcher.ts line 27 is new.",
                "The watcher takes its request options from KubernetesConnection, which builds "
                "them for node-fetch" + (" (they carry an https `agent`, which the native "
                                         "fetch does not accept)" if re.search(
                                             r"\bagent\b", connection) else "")
                + ". A maintainer could call the import a justified exception; none is "
                  "recorded in the ADR or in the file.",
                "Whether the author knew of ADR014 cannot be told from the repository.",
                "The pull request was merged after the window registered for Experiment 3 and "
                "is not in its 1-in-4 sample, so it does not change that experiment's count "
                "(0 of 408 sampled pull requests).",
            ]},
        "search": SEARCH,
        "posted_anywhere": False,
    }
    OUT.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    print("verdict", r.verdict)
    for f in findings:
        print(f["decision_id"], f["file"], f["line"], f["code"],
              "| moved" if f["same_line_removed_elsewhere_in_this_pull_request"] else "| new")
    print("frozen rules file findings:", len(frozen_findings))
    print(json.dumps(result["is_it_a_real_break"]["the_catch"], indent=1))
    print(r.report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
