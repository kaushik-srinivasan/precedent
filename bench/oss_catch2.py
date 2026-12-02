"""A second stale-rule catch on a real open-source repository, replayed offline.

primer/react recorded ADR 009 (renumbered 008 in July 2024): "use storybook's play functions to
write interaction tests for our components". ADR 018 (renumbered 017) superseded it: "For tests
involving interaction, use Playwright to visit a storybook story and interact with the component
directly". The superseding record was merged on 14 November 2023 (pull #3922, status
"Approved: in progress") and its status was set to Approved and Adopted on 17 March 2025
(pull #5783). Pull request #8513, merged on 14 October 2026, adds a Storybook story with a
``play`` function that clicks, types and asserts with ``expect``: an interaction test written the
way the superseded record prescribed. Its description lists "A consumer-managed focus example in
storybook with a `play` interaction test".

This script fetches the story file before and after that pull request (public GitHub, read
only, cached; file contents from raw.githubusercontent.com), records ADR 008 and ADR 017 in an
in-memory ledger, reverses ADR 008 with ``supersede`` and runs ``Precedent.review`` on the
change. Meko is the offline stand-in: nothing is written to Meko and nothing is posted anywhere.
The comparison is a rules file frozen before the reversal (ADR 008 still in force). Pull request
#8115 (merged 7 July 2026), which adds a ``play`` function used only to set up a visual state,
is reviewed the same way and reported separately as the weaker case.

    python -m bench.oss_catch2           # writes bench/results/oss-catch-2.json
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bench import history  # noqa: E402

OUT = ROOT / "bench" / "results" / "oss-catch-2.json"
REPO = "primer/react"
ADRS = f"https://github.com/{REPO}/blob/main/contributor-docs/adrs/"
PULL, WEAK = 8513, 8115
FILES = {PULL: "packages/react/src/ActionMenu/ActionMenu.examples.stories.tsx",
         WEAK: "packages/react/src/NavList/NavList.dev.stories.tsx"}
# The reversal, as read from the repository history (commits?path=... and the files at each sha).
REVERSAL = {
    "superseded_record_added": {"pull": 3922, "commit": "9d1401b38e",
                                "commit_date": "2023-11-14T23:02:54Z",
                                "what": "adds ADR 018 'Interaction testing (revisited)' (status "
                                        "table: Approved 🚧, Adopted 🚧) and a warning on ADR 009: "
                                        "'This ADR is superceded by ADR 018'"},
    "approved_and_adopted": {"pull": 5783, "commit": "774bbfa81c",
                             "merged_at": "2025-03-17T18:18:33Z",
                             "what": "sets ADR 017's status table to Approved ✅ and Adopted ✅"},
    "renumbered": {"pull": 4720, "commit": "219868e652", "commit_date": "2024-07-05T19:41:29Z",
                   "what": "adr-009-interaction-tests.md -> adr-008-interaction-tests.md, "
                           "adr-018-interaction-tests-revisited.md -> "
                           "adr-017-interaction-tests-revisited.md"},
}
OLD = dict(title="Use interaction testing in storybook to maintain components",
           rule="Going forward, we can use storybook's play functions to write interaction tests "
                "for our components.",
           scope=["packages/react/src/*.stories.tsx", "src/*.stories.tsx"],
           when="a component needs an interaction test",
           origin="primer/react contributor-docs/adrs/adr-008-interaction-tests.md (was ADR 009)",
           decision_id="ADR008")
NEW = dict(title="Interaction testing (revisited)",
           rule="For tests involving interaction, use Playwright to visit a storybook story and "
                "interact with the component directly. In order to perform interactions, use "
                "actions from Playwright.",
           scope=OLD["scope"],
           ban=[r"^\s*play\s*:\s*async\b", r"\.play\s*=\s*async\b"],
           when="a component needs an interaction test",
           origin="primer/react contributor-docs/adrs/adr-017-interaction-tests-revisited.md "
                  "(was ADR 018); supersedes ADR 008",
           decision_id="ADR017")


def cache() -> Path:
    d = Path(os.environ.get("PRECEDENT_OSS_CACHE", ".precedent/oss"))
    d.mkdir(parents=True, exist_ok=True)
    return d


def log(path: str) -> None:
    with (cache() / "calls.log").open("a", encoding="utf-8") as fh:
        fh.write(f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} {path}\n")


def cached(name: str, path: str) -> str:
    f = cache() / name
    if f.is_file():
        return f.read_text(encoding="utf-8")
    text = history.gh(path)
    f.write_text(text, encoding="utf-8", newline="\n")
    log(path)
    return text


def raw(path: str, sha: str) -> str:
    """A file at a commit, from raw.githubusercontent.com (not counted against the API limit)."""
    f = cache() / f"primer-{sha[:10]}-{path.replace('/', '_')}"
    if f.is_file():
        return f.read_text(encoding="utf-8")
    url = f"https://raw.githubusercontent.com/{REPO}/{sha}/{path}"
    req = urllib.request.Request(url, headers={"User-Agent": "precedent-case-study"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            text = r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        text = ""
    f.write_text(text, encoding="utf-8", newline="\n")
    log(url)
    return text


def days(a: str, b: str) -> int:
    t = lambda s: time.mktime(time.strptime(s, "%Y-%m-%dT%H:%M:%SZ"))  # noqa: E731
    return int((t(b) - t(a)) // 86400)


def replay(number: int) -> dict:
    from precedent import checks
    from precedent.core import Precedent
    from precedent.fake_meko import FakeMeko
    from precedent.ledger import Ledger

    pr = json.loads(cached(f"primer-pull-{number}.json", f"/repos/{REPO}/pulls/{number}"))
    assert pr["merged"] and pr["base"]["ref"] == "main"
    base, merge = pr["base"]["sha"], pr["merge_commit_sha"]
    listed = json.loads(cached(f"primer-pull-{number}-files.json",
                               f"/repos/{REPO}/pulls/{number}/files?per_page=100"))
    status = {f["filename"]: f["status"] for f in listed}
    path = FILES[number]
    old = {path: raw(path, base)} if status.get(path) != "added" else {}
    new = {path: raw(path, merge)}
    master = raw(path, "main")

    p = Precedent(FakeMeko("maintainer"), Ledger(":memory:"))
    p.learn(**OLD, status="active")
    frozen = p.ledger.decisions(("active",))          # a rules file frozen before the reversal
    kw = dict(NEW)
    p.supersede("ADR008", kw.pop("title"), kw.pop("rule"), **kw)
    added = checks.added_lines(old, new)
    frozen_findings = [f.as_dict() for d in frozen for f in checks.check_decision(d, added)]
    r = p.as_agent("precedent-review").review(old, new, f"{REPO}#{number}",
                                              author_agent=pr["user"]["login"])
    text = new[path].splitlines()
    play = [i + 1 for i, t in enumerate(text) if re.search(NEW["ban"][0] + "|" + NEW["ban"][1], t)]
    body = text[play[0] - 1:] if play else []
    end = next((i for i, t in enumerate(body[1:], 1) if re.match(r"^\s*\}\s*,?\s*$", t)
                and len(t) - len(t.lstrip()) <= len(body[0]) - len(body[0].lstrip())), len(body))
    block = body[:end + 1]
    return {
        "pull": number, "url": pr["html_url"], "title": pr["title"],
        "author": pr["user"]["login"], "merged_by": (pr.get("merged_by") or {}).get("login"),
        "merged_at": pr["merged_at"], "merge_commit": merge, "base_commit": base,
        "file": path, "file_status_in_pull_request": status.get(path),
        "days_after_superseded_record_added": days(
            REVERSAL["superseded_record_added"]["commit_date"], pr["merged_at"]),
        "days_after_approved_and_adopted": days(
            REVERSAL["approved_and_adopted"]["merged_at"], pr["merged_at"]),
        "play_function_lines_at_merge_commit": play,
        "play_function_uses": {
            "userEvent": sum("userEvent." in t for t in block),
            "expect": sum(bool(re.search(r"\bexpect\(", t)) for t in block)},
        "description_mentions_play_interaction_test": bool(re.search(
            r"(?i)`?play`?\s+interaction test", pr.get("body") or "")),
        "play_function_still_on_main_when_checked": bool(re.search(
            NEW["ban"][0] + "|" + NEW["ban"][1], master, re.M)),
        "review": {"verdict": r.verdict,
                   "findings": [{**f, "url": f"https://github.com/{REPO}/blob/{merge}/{f['file']}"
                                              f"#L{f['line']}"} for f in r.findings],
                   "superseded_decisions_met": r.resolution, "report": r.report},
        "frozen_rules_file_findings": frozen_findings,
    }


# What was searched by hand before this script was written (unauthenticated GitHub API).
API_CALLS = {"core": 17, "search": 3, "raw_githubusercontent_not_counted": 30,
             "note": "counted from the scratch call log; this script reuses those responses"}
SEARCHED = [
    {"repo": "backstage/backstage",
     "what": "ADR directory listing and the cached search 'is:pr is:merged merged:>2024-11-29 "
             "node-fetch' (112 hits) from the first catch, re-read without new calls",
     "superseded_pairs": ["ADR013 -> ADR014 (the first catch)"],
     "why_set_aside": "no other ADR in docs/architecture-decisions was seen marked superseded "
                      "(listing only; texts not re-read); the unscanned node-fetch pull "
                      "requests were not opened (no new calls spent)"},
    {"repo": "primer/react",
     "what": "contents/contributor-docs/adrs (27 files); raw texts of ADR 002, 005, 006, 008, "
             "009, 010, 011, 016, 017, 022; commits?path= for ADR 008/009, 010, 017/018 and for "
             "src/drafts/index.ts, packages/react/src/drafts/index.ts, "
             "packages/react/src/experimental/index.ts; search/issues for merged pull requests "
             "mentioning 'play function' (12 hits) and 'interactions.stories' (1 hit); files of "
             "pulls 8513, 8115, 7638, 4720",
     "superseded_pairs": ["ADR 002 -> ADR 009 (behaviour isolation)",
                          "ADR 005 -> ADR 016 (Box/sx -> CSS modules)",
                          "ADR 006 -> ADR 010 (drafts -> experimental)",
                          "ADR 008 -> ADR 017 (storybook play functions -> Playwright)"],
     "why_set_aside": {
         "ADR 002 -> 009": "not checkable by a simple code pattern",
         "ADR 005 -> 016": "ADR 016 keeps Box and the sx prop for backward compatibility (its "
                           "own example uses Box with sx), so new sx code does not break it",
         "ADR 006 -> 010": "ADR 010 was approved on 2023-02-21 but stayed 'Adopted: in "
                           "progress' until pull 4785 moved drafts to experimental on "
                           "2024-09-16. Components added to drafts in between (DataTable #2951, "
                           "Banner #4335, InlineMessage #4443, UnderlinePanels #4550, "
                           "KeybindingHint #4750 and others) came while the migration was "
                           "pending, and ADR 006 still read 'Proposed' at the approval commit; "
                           "no addition to the drafts index after 2024-09-16 was found",
         "ADR 008 -> 017": "kept: pull 8513 (catch) and pull 8115 (weaker case); pull 7638 "
                           "mentions play functions but adds none"}},
]
LIMITS = [
    "Unauthenticated API: no code search, so only pull requests whose text mentions 'play "
    "function' were found; other play functions added after 2025-03-17 may exist.",
    "The reversal has two dates: the superseding record and the 'superseded' warning were "
    "merged on 2023-11-14 with status 'Approved: in progress'; the status became Approved and "
    "Adopted on 2025-03-17. Days are given from both.",
    "ADR 017 does not ban play functions in words; it says interaction tests should use "
    "Playwright. The ban pattern recorded here reads that as 'no play functions in stories'.",
    "Whether the author knew of ADR 017 cannot be told from the repository. The author "
    "(tay1orjones) merged the pull request; the two review comments are from Copilot (one fixed "
    "the play function's use of canvasElement) and no comment mentions ADR 017 or Playwright.",
    "The play function is not shown to run in CI: the root and packages/react package.json "
    "list no Storybook test runner or @storybook/addon-vitest, so it may run only in "
    "Storybook's interactions panel.",
    "Only the story file of each pull request was replayed, not the whole diff.",
]


def main(argv: list[str] | None = None) -> int:
    catch, weak = replay(PULL), replay(WEAK)

    def entry(c: dict, why: str) -> dict:
        f = c["review"]["findings"][0] if c["review"]["findings"] else {}
        text = raw(c["file"], c["merge_commit"]).splitlines()
        return {
            "repo": REPO,
            "old_record": {"id": "ADR 008 (ADR 009 until 2024-07-05)", "says": OLD["rule"],
                           "url": ADRS + "adr-008-interaction-tests.md",
                           "marked": "first line warns 'This ADR is superseded by ADR 017'"},
            "new_record": {"id": "ADR 017 (ADR 018 until 2024-07-05)", "says": NEW["rule"],
                           "url": ADRS + "adr-017-interaction-tests-revisited.md",
                           "exceptions_in_the_text": "none"},
            "reversal": REVERSAL,
            "pull": c["pull"], "pull_url": c["url"], "title": c["title"], "author": c["author"],
            "merged_by": c["merged_by"], "merged_at": c["merged_at"],
            "merge_commit": c["merge_commit"],
            "file": c["file"], "file_status_in_pull_request": c["file_status_in_pull_request"],
            "line": f.get("line"),
            "code": text[f["line"] - 1].strip() if f else None,
            "line_url": f.get("url"),
            "days_elapsed": {"from_superseded_record_2023_11_14":
                             c["days_after_superseded_record_added"],
                             "from_approved_and_adopted_2025_03_17":
                             c["days_after_approved_and_adopted"]},
            "play_function_uses": c["play_function_uses"],
            "description_says_play_interaction_test":
                c["description_mentions_play_interaction_test"],
            "still_on_main_when_checked": c["play_function_still_on_main_when_checked"],
            "review_verdict": c["review"]["verdict"],
            "review_findings": c["review"]["findings"],
            "superseded_decisions_met": c["review"]["superseded_decisions_met"],
            "frozen_rules_file_result": {"findings": c["frozen_rules_file_findings"],
                                         "reading": "ADR 008 prescribes play functions and bans "
                                                    "nothing, so a rules file frozen at the old "
                                                    "rule flags nothing"},
            "why_not_an_allowed_exception": why,
        }

    result = {
        "what": "a search for further merged changes on real open-source repositories that "
                "follow a decision record the project had superseded, and what `precedent "
                "review` says about them offline",
        "collected_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "api_calls_made": API_CALLS,
        "searched": SEARCHED,
        "how": "Precedent.review on the one story file of each pull request that adds a play "
               "function (before: base commit; after: merge commit). ADR 008 recorded with no "
               "ban; ADR 017 recorded with a ban on `play: async` / `.play = async` in "
               "*.stories.tsx, and ADR 008 reversed by `supersede`. Offline stand-in for Meko, "
               "in-memory SQLite ledger. Script: bench/oss_catch2.py.",
        "catches": [
            entry(catch, "ADR 017 names no exception. The story is new and its play function "
                         "clicks, types and asserts with expect: an interaction test. The pull "
                         "request description lists 'A consumer-managed focus example in "
                         "storybook with a `play` interaction test'. It is a story file (where "
                         "ADR 008 put interaction tests), not a fixture, vendored file or doc."),
        ],
        "weaker_case": {**entry(weak, "same rule and pattern, but the play function only "
                                      "clicks to collapse a sub-nav so a visual regression "
                                      "screenshot shows that state, and asserts nothing; it is "
                                      "closer to story set-up than to an interaction test"),
                        "counted_as_a_catch": False},
        "null": False,
        "limits": LIMITS,
        "posted_anywhere": False,
    }
    OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8",
                   newline="\n")
    for c in (catch, weak):
        print(c["pull"], c["merged_at"], "verdict", c["review"]["verdict"],
              [(f["decision_id"], f["line"], f["snippet"]) for f in c["review"]["findings"]],
              "| frozen:", len(c["frozen_rules_file_findings"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
