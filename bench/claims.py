"""One source for every number said in the video, the deck, the README and the submission sheet.

`N` is read from the result files; nothing here is typed in by hand. `CLAIMS` ties a phrase to
the numbers it must carry. `audit(text)` checks a text both ways: a phrase that matches a claim
must carry the claim's numbers, and a number of a tracked kind ("14 of 15", "#34294",
"627 full days", "169 tests", "2.2x", ...) that stands outside every claim is reported as unsourced.
The video builder formats its cards and narration from `N`; `tests/test_numbers_match.py` runs
`audit` over what was written. Standard library only.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "bench" / "results"
SRC = {
    "r5": "bench/results/recall5-reading.json",
    "r5rows": "bench/results/recall5.jsonl",
    "drift": "bench/results/drift-reading.json",
    "oss": "bench/results/oss-catch.json",
    "wb": "bench/results/write-back.json",
    "metrics": "docs/metrics.json",
    "meko": "docs/MEKO_USAGE.md",
    "pr6": "bench/results/pr6-evidence.json",
    "backfill": "bench/results/supersession-backfill-check.json",
    "pr7": "bench/results/pr7-evidence.json",
    "x7": "bench/results/cross-repo-reading.json",
    "x7rows": "bench/results/cross-repo.jsonl",
    "x7b": "bench/results/cross-repo-7b-reading.json",
    "x7brows": "bench/results/cross-repo-7b.jsonl",
    "story": "demo/transcripts/freshness.json",
    "suite": "pytest --collect-only -q",
    "ledgerline": "demo/ledgerline/tests (def test_ count)",
}


def _json(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def second_family_rows() -> list[dict]:
    """Rows of Experiment 5b (Aider, a Google Gemini model): the exploratory replication."""
    rows = [json.loads(l) for l in (ROOT / SRC["r5rows"]).read_text(encoding="utf-8").splitlines() if l.strip()]
    return [r for r in rows if r.get("run") == "second_family" and r.get("tool") == "aider"]


def _pair(text: str) -> tuple[int, int]:
    a, b = re.fullmatch(r"(\d+) of (\d+)", text).groups()
    return int(a), int(b)


def _day(iso: str) -> str:
    d = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return f"{d.day} {d:%B %Y}"


def _utc(iso: str) -> datetime:
    return datetime.fromisoformat(iso.replace("Z", "+00:00"))


def _stamp(iso: str) -> str:
    """'2024-11-29T21:09:32Z' -> '29 November 2024, 21:09 UTC'."""
    d = _utc(iso)
    return f"{d.day} {d:%B %Y}, {d:%H:%M} UTC"


def full_days(earlier: str, later: str) -> int:
    """Whole 24-hour days elapsed between two UTC timestamps (the one place this is computed)."""
    return (_utc(later) - _utc(earlier)).days


def calendar_days(earlier: str, later: str) -> int:
    """Difference of the two UTC calendar dates (what a count by hand from the dates gives)."""
    return (_utc(later).date() - _utc(earlier).date()).days


def _hm(iso: str) -> str:
    """'2026-11-30T21:57:42Z' -> '21:57' (UTC, the minute it falls in)."""
    return f"{_utc(iso):%H:%M}"


def pr6() -> dict:
    """Pull request #6 as the public API returned it (bench/results/pr6-evidence.json): one commit, two statuses."""
    e = _json(SRC["pr6"])
    ok, bad = e["statuses_precedent_recall_in_time_order"]
    assert (ok["state"], bad["state"]) == ("success", "failure") and ok["created_at"] < bad["created_at"]
    assert e["pull_request"]["commits"] == 1 and e["head_commit"]["the_only_commit_of_the_pull_request"]
    main = e["main_commit_that_changed_the_ledger"]
    assert e["head_commit"]["committer_date"] < ok["created_at"] < main["committer_date"] < bad["created_at"]
    assert e["run_that_set_failure"]["head_sha"] == main["sha"] and e["run_that_set_failure"]["html_url"] == bad["target_url"]
    return dict(green=_hm(ok["created_at"]), red=_hm(bad["created_at"]), day=_day(bad["created_at"]),
                green_iso=ok["created_at"], red_iso=bad["created_at"], main_iso=main["committer_date"],
                seconds=int((_utc(bad["created_at"]) - _utc(ok["created_at"])).total_seconds()),
                sha=e["head_commit"]["sha"], main_sha=main["sha"], run=bad["target_url"], green_run=ok["target_url"],
                checks=e["pull_request"]["checks_tab"], url=e["pull_request"]["html_url"], said=bad["description"],
                mergeable_state=e["pull_request"]["mergeable_state"])


def pr7() -> dict:
    """Pull request #7 as the public API returned it (bench/results/pr7-evidence.json): open, never merged, every
    check run failed, and the commit status names the decision it breaks. This is the pull request to open to SEE red
    checks; pull request #6 is the one that went from green to red on one commit (a commit status; its check runs are green)."""
    e = _json(SRC["pr7"])
    pr, runs, sts = e["pull_request"], e["check_runs_on_the_head_commit"], e["statuses_on_the_head_commit"]
    assert pr["number"] == 7 and pr["state"] == "open" and pr["merged"] is False and pr["commits"] == 1
    assert runs and all(r["status"] == "completed" and r["conclusion"] == "failure" for r in runs), runs
    st = next(s for s in sts if s["context"] == "precedent-recall")
    assert st["state"] == "failure" and e["combined_status_of_the_head_commit"]["state"] == "failure"
    return dict(url=pr["html_url"], checks=pr["checks_tab"], sha=e["head_commit"]["sha"], said=st["description"],
                runs=sorted(r["name"] for r in runs), failed=len(runs), day=_day(st["created_at"]), branch=pr["head_branch"])


def numbers() -> dict:
    r5, dr, oss, wb = _json(SRC["r5"]), _json(SRC["drift"]), _json(SRC["oss"]), _json(SRC["wb"])
    h = _json(SRC["metrics"])["headline"]
    b5 = r5["second_family"]            # Experiment 5b: the exploratory replication with a second agent family
    c = dr["by_pattern_alone"]          # Experiment 4, pass B (the only pass on record): counted by the registered patterns
    meko = (ROOT / SRC["meko"]).read_text(encoding="utf-8")
    story = _json(SRC["story"])
    k = story["explain"]["keys"]["data"]            # decision K02 of the reversal story, as `precedent explain` gave it
    kf = story["runs"]["keys"]["rules_file"]["findings"][0]
    assert k["id"] == kf["decision_id"] and k["replaces"] and kf["file"].endswith("keys.py")
    none, _ = _pair(h["A_NONE"])
    n = dict(
        # Experiment 5b (Aider with a Google Gemini model; exploratory, pooled with nothing)
        bn=b5["n_per_arm"], bf=b5["after_reading"]["rules_file"]["stale"], bfp=b5["by_pattern_alone"]["rules_file"]["stale"],
        bc=b5["after_reading"]["recall"]["stale"], bcp=b5["by_pattern_alone"]["recall"]["stale"],
        b_file_ci=tuple(round(100 * x) for x in b5["after_reading"]["wilson_95_stale_share"]["rules_file"]),
        b_rec_ci=tuple(round(100 * x) for x in b5["after_reading"]["wilson_95_stale_share"]["recall"]),
        b_announced=b5["delivery"]["aider_announced_the_notice_file_at_step_2"], b_listed=b5["delivery"]["listed_by_the_recall_of_their_own_rule"],
        b_rows=len(second_family_rows()), b_model=b5["model"].split("/")[-1], b_version=b5["tool_version"],
        # drift (Experiment 4), pass B, per rules file
        drift_files={k_: (v["stale"], v["n"]) for k_, v in c["arms"].items()},
        fc_ret_cur=h["FC_RET_CUR"], fc_prec_cur=h["FC_PREC_CUR"],
        wb_rows={k_: (v["summary"]["stale_in_context"], v["summary"]["old_rule_given_without_a_warning"],
                      v["summary"]["current_in_context"]) for k_, v in wb["measures"].items()},
        wb_edits=(wb["write_back_summary"]["memory_update"]["ok"],
                  sum(wb["write_back_summary"]["memory_update"][k_] for k_ in ("ok", "failed", "skipped"))),
        # drift (Experiment 4), pass B: OpenCode on free models, by the registered patterns, not complete
        c=c["tools_pooled_stale"], cn=c["tools_pooled_n"], cp=c["precedent_stale"], cpn=c["precedent_n"],
        cruns=dr["runs"], c_pct=round(100 * c["tools_pooled_stale"] / c["tools_pooled_n"]),
        c_p=f'{c["fisher_p"]:.4f}', c_ci=tuple(round(100 * x) for x in c["wilson_95_tools"]),
        cp_ci=tuple(round(100 * x) for x in c["wilson_95_precedent"]),
        # the Backstage catch
        pr=oss["change"]["pull"],
        # full days elapsed between the two merges, computed here from the two UTC timestamps
        days=full_days(oss["reversal"]["merged_at"], oss["change"]["merged_at"]),
        days_in_file=oss["change"]["days_after_the_reversal"],
        cal_days=calendar_days(oss["reversal"]["merged_at"], oss["change"]["merged_at"]),
        merged_utc=_stamp(oss["change"]["merged_at"]), reversed_utc=_stamp(oss["reversal"]["merged_at"]),
        line=oss["review"]["findings"][0]["line"], file=oss["review"]["findings"][0]["file"],
        code=oss["review"]["findings"][0]["code"], verdict=oss["review"]["verdict"],
        found=len(oss["review"]["findings"]), new=h["OSS_NEW"],
        frozen=len(oss["frozen_rules_file"]["findings"]),
        comments=oss["is_it_a_real_break"]["the_catch"]["review_comments_on_the_pull_request"],
        merged=_day(oss["change"]["merged_at"]), reversed=_day(oss["reversal"]["merged_at"]),
        # compliance and prompt cost (first experiments)
        none=none, applicable=_pair(h["A_NONE"])[1], stuffed=_pair(h["A_STUFFED"])[0], prec=_pair(h["A_PREC"])[0],
        ratio=h["PT_RATIO"], ratio_paired=h["SP_RATIO"], ratio_lo=h["SP_LO"], ratio_hi=h["SP_HI"],
        all_runs=h["ALL_RUNS"], all_models=h["ALL_MODELS"],
        # context only: the old rule reaching the agent
        fc_n=h["FC_N"], fc_file=h["FC_FILE"], fc_ret=h["FC_RET"], fc_prec=h["FC_PREC"],
        # write-back: the old rule in Meko's own hits, before and after
        wb_n=wb["measures"]["before"]["summary"]["of"],
        wb_before=wb["measures"]["before"]["summary"]["stale_in_context"],
        wb_after=wb["measures"]["after"]["summary"]["stale_in_context"],
        wb_before_unwarned=wb["measures"]["before"]["summary"]["old_rule_given_without_a_warning"],
        wb_after_unwarned=wb["measures"]["after"]["summary"]["old_rule_given_without_a_warning"],
        # Meko's self-learning replay, as written in docs/MEKO_USAGE.md
        sl_low=re.search(r"scored \*\*(0\.\d+) \(low", meko).group(1),
        sl_high=re.search(r"\*\*(0\.\d+) \(high\)", meko).group(1),
        # the decision walked through in the video: who recorded it, what it replaced, the line it blocked
        k_id=k["id"], k_old=k["replaces"][0], k_by=k["recorded_by"], k_line=kf["line"], k_file=kf["file"],
        k_agent=story["runs"]["keys"]["rules_file"]["agent"],
        # pull request #6: the same commit, green then red (times in UTC, from the public API)
        pr6=pr6(),
        # pull request #7: open, never merged, every check run red
        pr7=pr7(),
    )
    return n


def collected_tests(refresh: bool = False) -> int:
    """Number of tests pytest collects, cached on the test files' names, sizes and times."""
    files = sorted(p for p in (ROOT / "tests").rglob("*.py"))
    key = hashlib.sha256("|".join(
        f"{p.relative_to(ROOT).as_posix()}:{p.stat().st_size}:{p.stat().st_mtime_ns}" for p in files).encode()).hexdigest()
    cache = ROOT / ".pytest_cache" / "collected_tests.json"
    if cache.exists() and not refresh:
        try:
            c = json.loads(cache.read_text(encoding="utf-8"))
            if c.get("key") == key:
                return int(c["count"])
        except (ValueError, KeyError):
            pass
    venv = ROOT / ".venv" / "Scripts" / "python.exe"
    exe = str(venv) if venv.exists() else sys.executable
    out = subprocess.run([exe, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", "tests"],
                         cwd=ROOT, capture_output=True, text=True, timeout=300).stdout
    m = re.search(r"^(\d+) tests? collected", out, re.M)
    per_file = re.findall(r"^tests[\/]\S+\.py: (\d+)$", out, re.M)      # the form -q takes when the project adds its own -q
    if "error" in out.lower() or not (m or per_file):
        raise RuntimeError("pytest --collect-only gave no count: " + out[-400:])
    count = int(m.group(1)) if m else sum(map(int, per_file))
    cache.parent.mkdir(exist_ok=True)
    cache.write_text(json.dumps({"key": key, "count": count}), encoding="utf-8")
    return count


def ledgerline_tests() -> int:
    """Tests of the demo service itself (not of this project's suite)."""
    return sum(len(re.findall(r"^def test_", p.read_text(encoding="utf-8"), re.M))
               for p in (ROOT / "demo" / "ledgerline" / "tests").rglob("*.py"))


def e7_numbers(tool: str = "aider", src: str = "x7") -> dict:
    """Experiment 7 (a rule reversed in one repository, work in another) for one tool, from the reading file.

    s / p: files written to the old rule in the `synced_files` arm and in the `precedent` arm, after every "neither"
    was read; sp / pp: the same by pattern alone. Nothing is pooled across tools. `src="x7b"`: Experiment 7b, the
    Aider part run again by itself (its own reading file; pooled with nothing, and never said without the first run)."""
    t = _json(SRC[src])["by_tool"][tool]
    read, pat, ev = t["after_reading"], t["by_pattern_alone"], t["evidence"]
    pct = lambda pair: tuple(round(100 * x) for x in pair)
    return dict(
        tool=t["tool_name"], model=t["model"].split("/")[-1], n=t["n_per_arm"], completed=t["completed"],
        s=read["synced_files"]["stale"], p=read["precedent"]["stale"],
        sp=pat["synced_files"]["stale"], pp=pat["precedent"]["stale"],
        s_cur=read["synced_files"]["current"], s_nei=read["synced_files"]["neither"],
        p_cur=read["precedent"]["current"], p_nei=read["precedent"]["neither"],
        sp_nei=pat["synced_files"]["neither"], pp_nei=pat["precedent"]["neither"], pp_cur=pat["precedent"]["current"],
        ci_s=pct(read["wilson_95_stale_share"]["synced_files"]), ci_p=pct(read["wilson_95_stale_share"]["precedent"]),
        ci_sp=pct(pat["wilson_95_stale_share"]["synced_files"]), ci_pp=pct(pat["wilson_95_stale_share"]["precedent"]),
        fisher_read=f'{read["fisher_p"]:.1e}', fisher_pat=f'{pat["fisher_p"]:.1e}',
        brief=ev["brief_has_the_current_decision"], brief_text=ev["brief_text_seen_by_the_session_holds_the_new_rule"],
        brief_old=ev["brief_text_seen_by_the_session_holds_the_old_rule"],
        fired=ev["precedent_mechanism_fired"], reread=ev.get("reread_hook_fired_with_the_old_text"),
        files_old=ev["rules_files_identical_and_old"], sessions=t["sessions_graded"],
        turns=t["meko_turns"], cost=t["usage"].get("cost_usd"), usage=t["usage"], cli=t.get("cli_version", ""),
        against=t["against_precedent"], against_read=t["against_precedent_after_reading"],
        n_p=t["n_per_arm_precedent"], both=t["tickets_graded_in_both_arms"],
        retries=t["attempts"]["sessions_with_a_second_attempt"],
        res=t.get("supersession_resolution"), briefs=t.get("briefs_in_run_order"))


def backfill_numbers() -> dict:
    """The supersession records backfilled into Meko on 2 December 2026 and the read-only check after it.

    m of n: reversals the lookup resolved from Meko, of those checked; none: (datapack, without a record, reversed)
    for every ledger that still holds reversals with no record written to Meko, read from the ledgers alone."""
    d = _json(SRC["backfill"])
    c = d["check"]
    return dict(m=c["resolved_from_meko"], n=len(c["pairs"]), fallback=c["resolved_from_postgres_fallback"],
                calls=d["backfill"]["meko_calls_total"], turns=d["backfill"]["conversation_turns"] + c["conversation_turns"],
                written=d["backfill"]["pairs_written"],
                none=[(s["datapack"], s["no_record"], s["superseded"]) for s in d["ledgers_without_a_meko_record"]["schemas"]])


BF = backfill_numbers()
X7B = e7_numbers("aider")              # Experiment 7, Aider's part (the first run, not completed)
X7R = e7_numbers("aider", "x7b")      # Experiment 7b: the Aider part run again by itself, in a seeded random order: the headline
N = numbers()
D = r"(\d+)"
P = rf"{D} of {D}"

# ---------------------------------------------------------------- one wording
# Deviation from preregistration (2026-12-06): one tool integration and all of its results were withdrawn from the public
# release. Experiment 5 (runs 1 and 2), Experiment 6 and the primary arm of Experiment 7 went with it; Experiment 7b is the
# headline. The note is said in these words wherever it is said.
DEVIATION = ("Deviation from preregistration (2026-12-06): one tool integration and all of its results were withdrawn from the "
             "public release. As a result, Experiment 5 (runs 1 and 2), Experiment 6 and the primary arm of Experiment 7 are "
             "withdrawn pending re-run with other tools, and the two-tool live demonstration is withdrawn. Experiment 4 retains "
             "about a quarter of its rows. Experiment 7b is now the headline result. All aggregates were recomputed over the "
             "remaining rows. Re-runs are covered by a dated addendum (PREREG_ADDENDUM_2026-12-06).")
# The limit that the withdrawn control left behind, said in these words on the README and in DETAILS.
KNOWN_LIMIT = ("Known limit: in a since-withdrawn experiment, a hook that re-reads a synced rules file performed as well as "
               "Precedent. Until it is re-run (addendum 2026-12-06), assume this alternative may match Precedent.")
# Experiment 5b, the run of Experiment 5's design with Aider, is said in one wording wherever it is said: the word
# "exploratory", the tool and the model family, the sessions per arm, and the two counts. No test and no pooling.
RUN5B = "exploratory replication with Aider on a Gemini model"
E5B = RUN5B + ", {n} sessions per arm: the old rule shipped in {f} of {n} with a rules file, {r} of {n} with the recall notice"
E5B_RX = (rf"[Ee]xploratory replication with Aider on a Gemini model, {D} sessions per arm: the old rule shipped in {P} "
          rf"with a rules file, {P} with the recall notice")
# The two baselines of the compliance experiment are different comparisons and are always said in these words.
# Pull request #6 is said in one sentence wherever it is said: one commit, the two times, what changed in between.
PR6 = "same commit, green at {green} UTC, red at {red} UTC after the rule changed on main"
PR6_RX = r"same commit, green at (\d\d:\d\d) UTC, red at (\d\d:\d\d) UTC after the rule changed on main"
BASELINE_NONE = "{none} decision checks failed with no shared context; {prec} with Precedent"
BASELINE_FILE = "against a complete, up-to-date rules file: {both} in both arms (a tie)"
BASELINE_NONE_RX = rf"{P} decision checks failed with no shared context(?:;| \|) {P} with Precedent"
BASELINE_FILE_RX = rf"[Aa]gainst a complete, up-to-date rules file: {P} in both arms \(a tie\)"


def cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def e5b_sentence(capital: bool = False) -> str:
    """Experiment 5b in its one wording: always called exploratory, always with its sessions per arm, never beside a test."""
    text = E5B.format(n=N["bn"], f=N["bf"], r=N["bc"])
    return cap(text) if capital else text


# ONE vocabulary for what each experiment's control was (cc17, after a judge found Experiment 7's control called "synced
# rules files" on a card: those files were in sync WITH EACH OTHER inside the second repository and STALE). Every card,
# caption and doc line takes its label from here; `label_errors` below is what tests/test_numbers_match.py runs over the
# documents. The arm ids in the recorded rows (`synced_files`) and PREREG's registered text are history and are not changed.
E4_LABEL = "rules files out of sync across tools (each reversal reached one of four files)"
E5_CONTROL_LABEL = "a rules file that was not updated"
E6_CONTROL_LABEL = "a hook re-reading a rules file that was kept in sync"
E7_CONTROL_SHORT = "the repository's own rules files, in sync with each other but stale"
E7_CONTROL_LABEL = E7_CONTROL_SHORT + " (written before the rule changed in the other repository), plus the re-read hook"
# Aider has no prompt hook: in Experiment 7's Aider rows and in Experiment 7b the same stale file is named under `read:`,
# so Aider adds it to every message by itself (PREREG: "its equivalent of the re-read hook").
E7B_CONTROL_LABEL = (E7_CONTROL_SHORT + " (written before the rule changed in the other repository), which the tool loads "
                     "again with every message (its equivalent of the re-read hook)")
CONTROL_LABELS = {"4": E4_LABEL, "5": E5_CONTROL_LABEL, "5b": E5_CONTROL_LABEL, "6": E6_CONTROL_LABEL,
                  "7": E7_CONTROL_LABEL, "7b": E7B_CONTROL_LABEL}
# How a label family is recognised in running text, and which experiments may carry it.
_FAMILY = {
    "out of sync across tools": (r"out of sync|not in sync|NOT in sync", {"4"}),
    "not updated": (r"(?:was|were) not updated|nobody (?:synced|updated)|never synced|unsynced|not synced", {"5", "5b"}),
    "kept in sync": (r"kept in sync|synced rules file\b|synced file\b|keeps? (?:that|the) file in sync", {"6"}),
    "in sync with each other but stale": (r"in sync with each other|synced rules files|synced files\b|synced-but-old", {"7", "7b"}),
}
BANNED_LABELS = (r"synced rules files", r"nobody synced", r"synced-but-old")


def label_errors(text: str) -> list[str]:
    """Lines or sentences of `text` that pair an experiment with another experiment's control label.

    A segment (a sentence, a table row or a card line) that names exactly ONE of Experiments 4, 5, 5b, 6, 7, 7b may only
    carry that experiment's label family; Experiment 7's family must come with "stale" in the same segment; and the old
    wordings in BANNED_LABELS are refused wherever they stand. Segments naming several experiments, or carrying the named
    experiment's own label beside another, compare them and are checked for the banned wordings only."""
    out = []
    for seg in re.split(r"(?<=[.;!?])\s+(?=[A-Z(\[*`])|\n\s*\n|\n[-*] |\"\s*,\s*\"", text):
        seg = " ".join(seg.split())
        if not re.search(r"sync|not updated", seg):
            continue
        plain = re.sub(r"`[^`]*`|\b\w*_\w*\b", " ", seg)          # code identifiers such as `synced_files` are history
        for rx in BANNED_LABELS:
            if re.search(rx, plain):
                out.append(f"old wording /{rx}/: {seg[:160]}")
        named = set(m.lower() for m in re.findall(r"Experiments? (\d+b?)\b", plain)) & set(CONTROL_LABELS)
        named |= {m.lower() for m in re.findall(r"Experiment \d+b? and (?:Experiment )?(\d+b?)\b", plain)} & set(CONTROL_LABELS)
        fams = {name for name, (rx, _) in _FAMILY.items() if re.search(rx, plain)}
        if "in sync with each other but stale" in fams and not re.search(r"\bstale\b", plain):
            out.append(f"Experiment 7's label without 'stale': {seg[:160]}")
        if len(named) == 1:
            (e,) = named
            own = {f for f in fams if e in _FAMILY[f][1]}
            for fam in fams - own if not own else ():      # a sentence that also carries its own label is a comparison
                if e not in _FAMILY[fam][1]:
                    out.append(f"Experiment {e} paired with the label '{fam}': {seg[:160]}")
    return out


HOOK = "It works when the tools' rules files are not in sync."
# Experiment 4: only pass B is on record (OpenCode on free models, not complete), counted by the registered patterns.
PLAIN = ("Four rules files, each reversal written into one of them: agents followed a reversed rule in "
         "{c} of {cn} tickets; with a Precedent brief, {cp} of {cpn}.")
PLAIN_SOURCE = ("Experiment 4, pre-registered; pass B, {runs} graded runs of OpenCode on free models, not complete, counted by the "
                "registered patterns with no file read yet; its other two passes were withdrawn")


# Experiment 7b (cross-repository, Aider) is the headline. The registration says that wherever one of the two Aider
# results is quoted, the other is quoted with it: every wording of 7b carries the first run's counts, and nothing is pooled.
# What is true by construction (the control arm's files hold only old rules) is never called a finding.
E7 = ("a rule was reversed in one repository, and the work was in another: with that repository's own rules files, in sync with each other but stale, "
      "{s} of {n} files followed the old rule; with Precedent, {p} of {n}")
E7_RX = r"in sync with each other but stale, (\d+|[a-z]+) of (\d+|[a-z]+) files followed the old rule; with Precedent, (\d+|[a-z]+) of (\d+|[a-z]+)"
E7_CARD = "{s} of {n} files followed the old rule with the repository's own rules files, in sync with each other but stale; {p} of {n} with Precedent"
E7_TOOL = "Aider on a Gemini model, {n} tickets per arm, in a seeded random order; Experiment 7b"
E7_FIRST = "its first run, not completed, gave {s0} of {n0} against {p0} of {n0} (p = {pf0})"
E7_B = ("Experiment 7's own Aider run, pooled with nothing and not completed ({both} tickets graded in both arms where the registration asks for 8; "
        "Aider on a Gemini model, {n} files graded per arm): {s} of {n} against {p} of {n}, and its brief missed the decision in force in {m} of {n} sessions, "
        "each of which wrote the old rule")
E7_FRONT_R_BRIEF = "The brief named the decision in force in {b} of {n} sessions; in the first run it missed it in {m0} of {n0}"
E7_R = ("Experiment 7b, Aider run by itself in a seeded random order, after one tidy of the datapack and with the supersession "
        "records in Meko (registered before it ran, pooled with nothing; {n} tickets per arm): {s} of {n} against {p} of {n} "
        "(by pattern, before the reading: {sp} of {n} against {pp} of {n}); the brief named the decision in force in {b} of {n} sessions; "
        "{f} file was still written to the old rule although its brief named the current one")
E7_R_CARD = ("Experiment 7b, Aider on a Gemini model, {n} tickets per arm: {s} of {n} against {p} of {n}",
             "Its first run, not completed: {s0} of {n0} against {p0} of {n0} (p = {pf0})")
E7_RES = "{m} of {t} superseded hits were resolved from Meko's own record and {f} from the ledger fallback"
E7_RES_SAID = "In Experiment 7b's nine briefs, " + E7_RES
MEKO_RECORD_SAID = "Meko returns that record itself: {m} of {n} in a read-only check, and {r} of {t} in Experiment 7b's nine briefs"
E7_CAVEAT = ("An organisation-wide shared rules repository that every repository pulls in was not tested; "
             "the control arm's files were old by construction, because nobody copied the change")


def e7_resolution(capital: bool = False) -> str:
    """'in Experiment 7b's nine briefs, 25 of 25 superseded hits were resolved from Meko's own record and 0 from the ledger fallback'."""
    r = X7R["res"]
    assert X7R["n_p"] == 9 and r["resolved_from_meko_record"] + r["resolved_from_postgres_fallback"] == r["superseded_hits_in_the_nine_briefs"]
    text = E7_RES_SAID.format(m=r["resolved_from_meko_record"], t=r["superseded_hits_in_the_nine_briefs"], f=r["resolved_from_postgres_fallback"])
    return text if capital else text[0].lower() + text[1:]


def first_p() -> str:
    """Experiment 7's first Aider run, Fisher exact after reading, two-sided, at two decimals (0.57)."""
    return f"{float(X7B['fisher_read']):.2f}"


def e7_rerun(template: str, **more) -> str:
    """One of the Experiment 7b wordings, filled from the two reading files (the rerun's and the first run's)."""
    x, o = X7R, X7B
    assert x["completed"] and x["n"] == x["n_p"] and not o["completed"] and o["n"] == o["n_p"], "the wordings say 'not completed' of the first run only"
    b, n = x["brief"].split(" of ")
    assert int(n) == x["n"]
    stale_briefed = len(x["against_read"]["followed_the_stale_files_over_the_brief"])
    assert stale_briefed == x["p"] == 1 and not x["against_read"]["brief_missed_the_current_decision"], "the wording says one file, briefed"
    kw = dict(n=x["n"], s=x["s"], p=x["p"], sp=x["sp"], pp=x["pp"], b=b, f="one", s0=o["s"], p0=o["p"], n0=o["n"], pf0=first_p(),
              m0=len(o["against"]["brief_missed_the_current_decision"]))
    return template.format(**(kw | more))


def e7_sentence(capital: bool = False) -> str:
    text = E7.format(s=X7R["s"], n=X7R["n"], p=X7R["p"])
    return cap(text) if capital else text


# The first sentence a newcomer reads on the README and on the submission sheet (cc16): what it is and for whom, in
# plain words, with no number and none of the project's own terms.
OPENER = ("Precedent is a shared memory of team decisions for teams that run coding agents: when a rule is reversed, agents are "
          "briefed on the new one and a change written to the old one is blocked in review.")
# Experiment 4 on one line, for a compact card.
E4_CARD = "{c} of {cn} followed a reversed rule; {cp} of {cpn} with a Precedent brief"
E4_SAID = "With rules files out of sync across tools, " + E4_CARD + "."
# The prompt cost, said as measured: which arms, which benchmark, the paired ratio and its interval.
PROMPT_COST = ("On the main benchmark ({runs} graded runs of real coding agents on {models} free models), the arm handed a complete, "
               "up-to-date rules file read {r}x the prompt tokens per run of the arm handed a Precedent brief (95% interval {lo}x to {hi}x, "
               "runs paired by ticket, model and pass), for the same compliance")


def e4_card() -> str:
    return E4_CARD.format(c=N["c"], cn=N["cn"], cp=N["cp"], cpn=N["cpn"])


def prompt_cost_sentence() -> str:
    """'On the main benchmark (120 graded runs ... 3 free models), the arm handed a complete, up-to-date rules file read
    2.2x the prompt tokens per run of the arm handed a Precedent brief (95% interval 1.9x to 2.6x, ...), for the same
    compliance'. The two arms failed the same number of decision checks (asserted here), which is what 'same' means."""
    h = _json(SRC["metrics"])["headline"]
    assert h["A_STUFFED"] == h["A_PREC"] and N["ratio"] == N["ratio_paired"], "same compliance; one ratio at one decimal"
    return PROMPT_COST.format(runs=N["all_runs"], models=N["all_models"], r=N["ratio_paired"], lo=N["ratio_lo"], hi=N["ratio_hi"])


LEAD_CLAIM = "When your team reverses a rule, the work already under way finds out, in your other repositories too."
LEAD_PROOFS = ("turned red with no new commit", "a real merged change", "names who was told")
LIMITS_LINE = "small samples"


def e7_both_tools(capital: bool = True, rerun: bool = True) -> str:
    """The headline: 'A rule was reversed in one repository ... 8 of 9 ...; with Precedent, 1 of 9 (Aider on a Gemini model,
    9 tickets per arm, in a seeded random order; Experiment 7b). Its first run, not completed, gave 7 of 8 against 5 of 8.'
    With `rerun` (the long form, for DETAILS and the demo page) the briefs of both runs are said too. The name is kept
    for the generators that call it."""
    text = f"{e7_sentence(capital)} ({e7_rerun(E7_TOOL)}). " + cap(e7_rerun(E7_FIRST)) + "."
    return text + (" " + e7_rerun(E7_FRONT_R_BRIEF) + "." if rerun else "")


def e7_card() -> str:
    return E7_CARD.format(s=X7R["s"], n=X7R["n"], p=X7R["p"])


def e7_detail() -> str:
    """Experiment 7b's detail, the first run's counts beside it and the registered caveat, in fixed wordings."""
    missed = len(X7B["against"]["brief_missed_the_current_decision"])
    assert X7B["n"] == X7B["n_p"], "one n is said for both arms"
    # the wording says "each of which wrote the old rule": true only while the two lists are the same
    assert sorted(X7B["against_read"]["old_rule_written_where_the_brief_missed_the_decision"]) == sorted(X7B["against"]["brief_missed_the_current_decision"])
    text = e7_rerun(E7_R) + ". "
    text += cap(E7_B.format(n=X7B["n"], s=X7B["s"], p=X7B["p"], m=missed, both=X7B["both"])) + ". "
    return text + E7_CAVEAT + "."


def plain_result() -> str:
    """Experiment 4 (pass B, by pattern) in one sentence."""
    return PLAIN.format(c=N["c"], cn=N["cn"], cp=N["cp"], cpn=N["cpn"])


def plain_source() -> str:
    return PLAIN_SOURCE.format(runs=N["cn"] + N["cpn"])


# Pull request #7 is the one to open to see red checks. One sentence, built from the evidence file.
PR7 = 'open and blocked with red checks: {runs} all failed, and the status `precedent-recall` reads "{said}"'
PR7_ORDER = ("review", "recall", "precedent-recall (blocked)")


def pr7_sentence(capital: bool = False) -> str:
    """'open and blocked with red checks: `review`, `recall` and `precedent-recall (blocked)` all failed, and ...'."""
    names = sorted(N["pr7"]["runs"], key=PR7_ORDER.index)
    runs = ", ".join(f"`{x}`" for x in names[:-1]) + f" and `{names[-1]}`"
    text = PR7.format(runs=runs, said=N["pr7"]["said"])
    return cap(text) if capital else text


def pr6_sentence(capital: bool = False) -> str:
    """'same commit, green at 21:57 UTC, red at 22:00 UTC after the rule changed on main'."""
    text = PR6.format(green=N["pr6"]["green"], red=N["pr6"]["red"])
    return cap(text) if capital else text


def baseline_none(none: str | None = None, prec: str | None = None) -> str:
    """'14 of 145 decision checks failed with no shared context; 0 of 145 with Precedent'."""
    return BASELINE_NONE.format(none=none or f"{N['none']} of {N['applicable']}", prec=prec or f"{N['prec']} of {N['applicable']}")


def baseline_file(both: str | None = None, capital: bool = False) -> str:
    """'against a complete, up-to-date rules file: 0 of 145 in both arms (a tie)'."""
    text = BASELINE_FILE.format(both=both or f"{N['stuffed']} of {N['applicable']}")
    return cap(text) if capital else text


def claims(tests: int | None = None) -> list[tuple[str, str, tuple, str]]:
    """(name, phrase pattern, the numbers its groups must carry, source)."""
    n = N
    out = [
        # --- Experiment 5b: the exploratory replication with Aider (Experiment 5's own runs are withdrawn)
        ("e5b replication", E5B_RX, (n["bn"], n["bf"], n["bn"], n["bc"], n["bn"]), "r5"),
        ("e5b per arm (caveats card)", rf"Aider, free Gemini model, {D} per arm", (n["bn"],), "r5"),
        # --- Experiment 4, pass B (by the registered patterns; not complete)
        ("drift lead", rf"followed a reversed rule in {P} tickets; with a Precedent brief, {P}",
         (n["c"], n["cn"], n["cp"], n["cpn"]), "drift"),
        ("drift lead (card)", rf"{P} with a Precedent brief", (n["cp"], n["cpn"]), "drift"),
        ("drift lead (card, files)", rf"{P} followed a reversed rule", (n["c"], n["cn"]), "drift"),
        ("drift lead, runs", rf"pass B, {D} graded runs of OpenCode on free models", (n["cn"] + n["cpn"],), "drift"),
        ("e7 first run, p", r"first run, not completed[:,]? (?:gave )?\d+ of \d+ against \d+ of \d+ \(p = (0\.\d+)\)", (first_p(),), "x7"),
        ("drift table", rf"{P} against {P} \(drift, pass B", (n["c"], n["cn"], n["cp"], n["cpn"]), "drift"),
        # --- the Backstage catch
        ("backstage pull request", r"(?:[Pp]ull request \(?|backstage/backstage|Backstage )#(\d{3,})", (n["pr"],), "oss"),
        ("backstage pull request link", rf"backstage/backstage/pull/{D}", (n["pr"],), "oss"),
        ("backstage days", rf"\b{D} full days\b", (n["days"],), "oss"),
        ("backstage calendar days", rf"\b{D} calendar days\b", (n["cal_days"],), "oss"),
        ("backstage line", rf"(?:KubernetesWatcher\.ts(?:, line |:)|days, line ){D}", (n["line"],), "oss"),
        ("backstage frozen rules file", rf"\b{D} lines (?:flagged|for a frozen rules file)", (n["frozen"],), "oss"),
        ("backstage new lines", rf"blocked, {D} new line", (n["new"],), "metrics"),
        ("backstage findings", rf"{D} finding\(s\)", (n["found"],), "oss"),
        ("backstage review comments", rf"{D} review comments", (n["comments"],), "oss"),
        # --- earlier experiments, where they are mentioned
        ("no-context baseline", BASELINE_NONE_RX, (n["none"], n["applicable"], n["prec"], n["applicable"]), "metrics"),
        ("up-to-date file baseline", BASELINE_FILE_RX, (n["stuffed"], n["applicable"]), "metrics"),
        ("prompt cost", r"(\d+(?:\.\d+)?)x the prompt tokens", (n["ratio"],), "metrics"),
        ("prompt cost, interval", r"95% interval (\d+(?:\.\d+)?)x to (\d+(?:\.\d+)?)x", (n["ratio_lo"], n["ratio_hi"]), "metrics"),
        ("prompt cost, benchmark", rf"main benchmark \({D} graded runs of real coding agents on {D} free models\)", (n["all_runs"], n["all_models"]), "metrics"),
        ("context only", rf"{P} times with a rules file, {P} with retrieval alone, and {P} with Precedent",
         (n["fc_file"], n["fc_n"], n["fc_ret"], n["fc_n"], n["fc_prec"], n["fc_n"]), "metrics"),
        ("write-back, before", rf"[Bb]efore write-back(?: \||:) {P}(?: \||,) {P}",
         (n["wb_before"], n["wb_n"], n["wb_before_unwarned"], n["wb_n"]), "wb"),
        ("write-back, after", rf"[Aa]fter write-back(?: \||:) {P}(?: \||,) {P}",
         (n["wb_after"], n["wb_n"], n["wb_after_unwarned"], n["wb_n"]), "wb"),
        # --- Meko's self-learning replay and the live clip
        ("self-learning replay", r"(0\.\d+) to (0\.\d+)", (n["sl_low"], n["sl_high"]), "meko"),
        ("self-learning low", r"scored (0\.\d+)", (n["sl_low"],), "meko"),
        ("self-learning high", r"replay gave (0\.\d+)", (n["sl_high"],), "meko"),
        ("story line", rf"line {D} of keys\.py", (n["k_line"],), "story"),
        # --- Experiment 7b (the headline) and Experiment 7's own Aider run (the first run): always said together
        ("e7 cross-repository", rf"in sync with each other but stale, {P} files followed the old rule; with Precedent, {P}",
         (X7R["s"], X7R["n"], X7R["p"], X7R["n"]), "x7b"),
        ("e7 cross-repository (card)", rf"{P} files followed the old rule with the repository's own rules files, in sync with each other but stale; {P} with Precedent",
         (X7R["s"], X7R["n"], X7R["p"], X7R["n"]), "x7b"),
        ("e7 rerun with the first run", rf"Aider on a Gemini model, {D} tickets per arm, in a seeded random order; Experiment 7b\)\. Its first run, not completed, gave {P} against {P}",
         (X7R["n"], X7B["s"], X7B["n"], X7B["p"], X7B["n"]), "x7b"),
        ("e7 second family", rf"Aider on a Gemini model, {D} files graded per arm\): {P} against {P}, and its brief missed the decision in force in {P} sessions",
         (X7B["n"], X7B["s"], X7B["n"], X7B["p"], X7B["n"], len(X7B["against"]["brief_missed_the_current_decision"]), X7B["n"]), "x7"),
        ("e7 rerun, briefs of both runs", rf"brief named the decision in force in {P} sessions; in the first run it missed it in {P}",
         (*X7R["brief"].split(" of "), len(X7B["against"]["brief_missed_the_current_decision"]), X7B["n"]), "x7brows"),
        ("e7 rerun, detail", rf"pooled with nothing; {D} tickets per arm\): {P} against {P} \(by pattern, before the reading: {P} against {P}\); the brief named the decision in force in {P} sessions",
         (X7R["n"], X7R["s"], X7R["n"], X7R["p"], X7R["n"], X7R["sp"], X7R["n"], X7R["pp"], X7R["n"], *X7R["brief"].split(" of ")), "x7b"),
        ("e7 rerun card", rf"Experiment 7b, Aider on a Gemini model, {D} tickets per arm: {P} against {P}",
         (X7R["n"], X7R["s"], X7R["n"], X7R["p"], X7R["n"]), "x7b"),
        ("e7 rerun card, first run", rf"Its first run, not completed: {P} against {P}", (X7B["s"], X7B["n"], X7B["p"], X7B["n"]), "x7"),
        ("e7 rerun, resolution", rf"{P} superseded hits were resolved from Meko's own record and {D} from the ledger fallback",
         (X7R["res"]["resolved_from_meko_record"], X7R["res"]["superseded_hits_in_the_nine_briefs"], X7R["res"]["resolved_from_postgres_fallback"]), "x7brows"),
        # --- the supersession records backfilled into Meko, and the read-only check after it
        ("backfill check", rf"resolved {P} from Meko", (BF["m"], BF["n"]), "backfill"),
        ("meko record (said)", rf"returns that record itself: {P} in a read-only check, and {P} in Experiment 7b's nine briefs",
         (BF["m"], BF["n"], X7R["res"]["resolved_from_meko_record"], X7R["res"]["superseded_hits_in_the_nine_briefs"]), "x7brows"),
        ("backfill calls", rf"{D} Meko calls(?: \(15 conversations|: 15 conversations|, no conversation turn)", (BF["calls"],), "backfill"),
        # --- pull request #6: one commit, two statuses
        ("pr6 green then red", PR6_RX, (n["pr6"]["green"], n["pr6"]["red"]), "pr6"),
    ]
    # The suite's size is said in README.md and docs/DETAILS.md, where `bench.finalize --tests` writes it. It is not on
    # any card of the video or page of the deck (whose builder passes no `tests`): a number shown there had to be
    # re-rendered every time a test was added. A count written in there by hand has no claim and is a problem.
    if tests is not None:
        out.append(("test count", rf"(?<!standard library only, )\b{D} (?:offline )?tests\b", (tests,), "suite"))
        # the demo service has its own small suite, named as such where it is mentioned
        out.insert(0, ("demo service's own tests", rf"standard library only, {D} tests", (ledgerline_tests(),), "ledgerline"))
    return [(name, rx, tuple(str(x) for x in want), SRC[src]) for name, rx, want, src in out]


# Kinds of number that may not stand outside a claim.
TRACKED = r"\b\d+ of \d+\b|#\d{3,}|\b\d+ (?:full |calendar )?days\b|\b\d+ (?:offline )?tests\b|\b\d+(?:\.\d+)?x\b|\b0\.\d+\b(?!\.\d)"   # a score such as 0.21, not a version such as 0.86.2
# The README and the submission sheet carry other experiments' numbers too; there the tracked kinds are the ones below.
TRACKED_DOCS = r"\b\d+ of (?:15|33|145)\b|#\d{3,}|\b\d+ (?:full |calendar )?days\b|\b\d+ (?:offline )?tests\b|\b\d+(?:\.\d+)?x\b"
# Every mention of the suite's size, and of the Backstage day count, in any document.
TRACKED_COUNTS = r"\b\d+ (?:[a-z-]+ )?tests\b|\b6\d\d (?:[a-z]+ )?days\b"
TRACKED_ALL = TRACKED + (r"|\b\d+ (?:new )?lines?\b|\bline \d+\b|\b\d+ (?:independent )?runs\b|\b\d+ (?:agent )?sessions\b"
                         r"|\b\d+ review comments\b|\b\d+ finding")


def plain(text: str) -> str:
    """Markdown emphasis and code marks removed, white space collapsed."""
    return re.sub(r"\s+", " ", re.sub(r"[*`]", "", text)).strip()


COUNT_CLAIMS = ("test count", "demo service's own tests", "backstage days", "backstage calendar days")


def audit(text: str, tests: int | None = None, tracked: str = TRACKED_ALL,
          only: tuple | None = None) -> tuple[list[dict], list[str]]:
    """(claims found, problems). A problem is a claim with the wrong numbers or a tracked number outside any claim.

    `only` limits the check to the named claims (for long documents that carry many other
    experiments' numbers: there only the suite's size and the Backstage day count are checked)."""
    text = plain(text)
    found, spans, problems = [], [], []
    for name, rx, want, source in claims(tests):
        if only and name not in only:
            continue
        for m in re.finditer(rx, text):
            got = tuple(m.groups())
            spans.append(m.span())
            found.append({"claim": name, "text": m.group(0), "values": list(got), "source": source})
            if got != want:
                problems.append(f"{name}: '{m.group(0)}' says {got}, {source} says {want}")
    for m in re.finditer(tracked, text):
        if not any(a <= m.start() and m.end() <= b for a, b in spans):
            problems.append(f"no source for '{m.group(0)}' in '...{text[max(0, m.start() - 50):m.end() + 30]}...'")
    found.sort(key=lambda f: (text.find(f["text"]), f["claim"]))
    return found, problems


def spoken(n: int) -> str:
    """A count as the narrator says it: 14 -> 'fourteen', 627 -> 'six hundred and twenty seven'."""
    ones = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
            "seventeen eighteen nineteen").split()
    tens = "twenty thirty forty fifty sixty seventy eighty ninety".split()
    n = int(n)
    if n < 20:
        return ones[n]
    if n < 100:
        return tens[n // 10 - 2] + (" " + ones[n % 10] if n % 10 else "")
    if n < 1000:
        return ones[n // 100] + " hundred" + (" and " + spoken(n % 100) if n % 100 else "")
    raise ValueError(n)


# ---------------------------------------------------------------- every "N of 15"
DRIFT_FILES = {"AGENTS.md": "agents_md", "per-repo agent rules file": "rules_file", ".cursorrules": "cursorrules",
               "copilot-instructions.md": "copilot"}


def other_of15() -> list[tuple[str, str, set]]:
    """(name, phrase, the sets of numbers it may carry) for every "N of 15" in the documents."""
    n = N

    def S(*rows):
        return {tuple(str(x) for x in r) for r in rows}
    f = n["fc_n"]
    wb = n["wb_rows"]

    def row(k):                       # the row's two or three cells, each "N of 15"
        cells = [x for v in wb[k] for x in (v, n["wb_n"])]
        return S(cells, cells[:4])
    return [
        ("context only", rf"{P}(?: times)? with a rules file, {P} with retrieval alone(?: \||, and) {P}",
         S((n["fc_file"], f, n["fc_ret"], f, n["fc_prec"], f))),
        ("context only, handed", rf"{P} against {P} on what the agent is handed", S((n["fc_file"], f, n["fc_prec"], f))),
        ("context only, rules file row", rf"ADR log as a rules file[^|]*\| {P} \| {P}", S((n["fc_file"], f, f, f))),
        ("context only, retrieval row", rf"Retrieval alone[^|]*\| {P} \| {P}", S((n["fc_ret"], f, n["fc_ret_cur"], f))),
        ("context only, Precedent row", rf"Precedent \(Meko \+ ledger\) \| {P} \| {P}", S((n["fc_prec"], f, n["fc_prec_cur"], f))),
        ("context only (details)", rf"{D} times out of {D} with a rules file, {P} with Meko's hits used as they come, and {P} with Precedent",
         S((n["fc_file"], f, n["fc_ret"], f, n["fc_prec"], f))),
        ("context only (Meko table)", rf"{P} times after the ledger join, {P} with Meko's hits alone", S((n["fc_prec"], f, n["fc_ret"], f))),
        ("context only (criteria)", rf"{P} with a rules file, {P} with Precedent", S((n["fc_file"], f, n["fc_prec"], f))),
        ("context only, from the ledger", rf"The {P} above comes from the ledger", S((n["fc_prec"], f))),
        ("context only, referred to", rf"the {P} (?:reported above|in the table)", S((n["fc_ret"], f))),
        ("write-back, before", rf"Before write-back(?: \||:) {P}(?: \||,) {P}(?: \| {P})?", row("before")),
        ("write-back, after", rf"After write-back(?: \||:) {P}(?: \||,) {P}(?: \| {P})?", row("after")),
        ("write-back, old documents deleted", rf"After also deleting the old documents \| {P} \| {P}(?: \| {P})?", row("after_retire")),
        ("write-back, memory edits", rf"Meko accepted {P} memory edits", S(n["wb_edits"])),
        ("backfill check", rf"resolved {P} from Meko", S((BF["m"], BF["n"]))),
        ("backfill check (said)", rf"returns that record itself: {P} in a read-only check", S((BF["m"], BF["n"]))),
        ("reversals with no record in Meko", rf"(precedent-[a-z0-9-]+) {P}", S(*[x for x in BF["none"] if x[2] == 15])),
    ]


def md_units(text: str) -> list[tuple[None, str]]:
    """(None, text) for every heading, table row, list item and paragraph of a markdown text. (The first element once
    carried a run label of Experiment 5, whose runs are withdrawn; it is kept so the callers keep their shape.)"""
    out, cur = [], []

    def flush():
        if cur:
            out.append((None, " ".join(cur)))
            del cur[:]
    for line in text.splitlines():
        if re.match(r"#{1,6} ", line):
            flush()
            cur.append(line)
            flush()
        elif not line.strip():
            flush()
        elif line.lstrip().startswith("|"):
            flush()
            cur.append(line)
            flush()
        elif re.match(r"\s*(?:[-*]|\d+\.) ", line):
            flush()
            cur.append(line)
        else:
            cur.append(line)
    flush()
    return out


def audit_of15(units: list[tuple[None, str]], of: int = 15) -> tuple[list[dict], list[str]]:
    """Every "N of 15" in the units lies in a known phrase and carries that phrase's numbers."""
    others = other_of15()
    found, problems = [], []
    for _label, raw in units:
        text = plain(raw)
        spots = [m.span() for m in re.finditer(rf"\b\d+ of {of}\b", text)]
        if not spots:
            continue
        hits = []                                                    # (span, right?, name, what is wrong)
        for name, rx, allowed in others:
            for m in re.finditer(rx, text):
                got = tuple(g for g in m.groups() if g is not None)
                hits.append((m.span(), got in allowed, name,
                             f"{name}: '{m.group(0)}' says {got}, the result files say {sorted(allowed)}"))
        for a, b in spots:
            over = [h for h in hits if h[0][0] <= a and b <= h[0][1]]
            good = [h for h in over if h[1]]
            if good:
                found.append({"text": text[a:b], "claim": good[0][2]})
            elif over:
                problems.append(over[0][3])
            else:
                problems.append(f"no source for '{text[a:b]}' in '...{text[max(0, a - 60):b + 40]}...'")
    return found, list(dict.fromkeys(problems))


def audit_baselines(text: str) -> tuple[list[dict], list[str]]:
    """Every "N of 145" lies in one of the two baseline sentences and carries its numbers."""
    text = plain(text)
    want = {BASELINE_NONE_RX: tuple(str(N[k]) for k in ("none", "applicable", "prec", "applicable")),
            BASELINE_FILE_RX: tuple(str(N[k]) for k in ("stuffed", "applicable"))}
    found, spans, problems = [], [], []
    for rx, values in want.items():
        for m in re.finditer(rx, text):
            spans.append(m.span())
            found.append({"text": m.group(0),
                          "baseline": "no shared context" if rx == BASELINE_NONE_RX else "up-to-date rules file"})
            if tuple(m.groups()) != values:
                problems.append(f"'{m.group(0)}' says {tuple(m.groups())}, docs/metrics.json says {values}")
    for m in re.finditer(rf"\b\d+ of {N['applicable']}\b", text):
        if not any(a <= m.start() and m.end() <= b for a, b in spans):
            problems.append(f"'{m.group(0)}' stands without its baseline in '...{text[max(0, m.start() - 60):m.end() + 40]}...'")
    return found, problems
