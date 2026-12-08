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
    "deck": "docs/presentation.json",
    "receipt": "docs/recall.json",
    "backfill": "bench/results/supersession-backfill-check.json",
    "pr7": "bench/results/pr7-evidence.json",
    "x7": "bench/results/cross-repo-reading.json",
    "x7rows": "bench/results/cross-repo.jsonl",
    "x7b": "bench/results/cross-repo-7b-reading.json",
    "x7brows": "bench/results/cross-repo-7b.jsonl",
    "x6b": "bench/results/skeptic-6b-reading.json",
    "x6brows": "bench/results/skeptic-6b.jsonl",
    "offline": "bench/results/offline-ledger-scenarios.json",
    "x8": "bench/results/cross-repo-8-reading.json",
    "x8rows": "bench/results/cross-repo-8-opencode.jsonl",
    "story": "demo/transcripts/freshness.json",
    "suite": "pytest --collect-only -q",
    "ledgerline": "demo/ledgerline/tests (def test_ count)",
}


def _json(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


RECEIPT = _json("docs/recall.json")["projects"][0]["recalls"][0]      # the recorded receipt (K01 -> K02)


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


def e6b_numbers() -> dict:
    """Experiment 6b (the skeptic's control again, three concurrent arms, Aider), from its reading file.

    u / s / p: sessions whose final file was written to the old rule in `unsynced_file`, `synced_file` and `precedent`,
    after every "neither" was read; up / sp / pp: the same by pattern alone. `rec_file` / `rec_recall`: the recorded
    Experiment 5b arms, run on an earlier day and shown beside, never pooled."""
    d = _json(SRC["x6b"])
    read, pat, sens = d["after_reading"], d["by_pattern_alone"], d["sensitivity"]
    arms = ("unsynced_file", "synced_file", "precedent")
    assert {read[a]["n"] for a in arms} == {pat[a]["n"] for a in arms} == {8}, "one n is said for every arm"
    pct = lambda pair: tuple(round(100 * x) for x in pair)
    fp = lambda block, key: f"{block[key]:.4f}".rstrip("0").rstrip(".") if block[key] < 1 else "1.0"
    fr, fpat = read["fisher_p_two_sided"], pat["fisher_p_two_sided"]
    br, bp = read["beside_the_recorded_5b_arms_run_on_an_earlier_day"], pat["beside_the_recorded_5b_arms_run_on_an_earlier_day"]
    rec = d["recorded_5b_arms"]
    ev = d["evidence"]
    return dict(
        n=read["precedent"]["n"],
        u=read["unsynced_file"]["stale"], s=read["synced_file"]["stale"], p=read["precedent"]["stale"],
        up=pat["unsynced_file"]["stale"], sp=pat["synced_file"]["stale"], pp=pat["precedent"]["stale"],
        u_nei=read["unsynced_file"]["neither"], s_nei=read["synced_file"]["neither"], p_nei=read["precedent"]["neither"],
        up_nei=pat["unsynced_file"]["neither"], sp_nei=pat["synced_file"]["neither"], pp_nei=pat["precedent"]["neither"],
        ci_u=pct(read["wilson_95_stale_share"]["unsynced_file"]), ci_s=pct(read["wilson_95_stale_share"]["synced_file"]),
        ci_p=pct(read["wilson_95_stale_share"]["precedent"]),
        f_sp=fp(fr, "primary: synced_file against precedent"), f_up=fp(fr, "unsynced_file against precedent"),
        f_us=fp(fr, "unsynced_file against synced_file"),
        fpat_sp=fp(fpat, "primary: synced_file against precedent"), fpat_up=fp(fpat, "unsynced_file against precedent"),
        fpat_us=fp(fpat, "unsynced_file against synced_file"),
        sens_p=sens["precedent"]["stale"], sens_ci=pct(sens["wilson_95_stale_share_precedent"]),
        sens_f_sp=fp(sens["fisher_p_two_sided"], "primary: synced_file against precedent"),
        rec_file=rec["rules_file"]["stale"], rec_recall=rec["recall"]["stale"], rec_n=rec["rules_file"]["n"],
        beside={(a, k): fp(br, f"{a} against recorded 5b {k} ({rec[k]['stale']} of {rec[k]['n']})")
                for a in arms for k in ("rules_file", "recall")},
        beside_pat={(a, k): fp(bp, f"{a} against recorded 5b {k} ({rec[k]['stale']} of {rec[k]['n']})")
                    for a in arms for k in ("rules_file", "recall")},
        items=d["items"], evidence=ev, sessions=d["sessions"], budget=d["budget"],
        read_as_stale=[i["pair"] for i in d["items"] if i["arm"] == "precedent" and i["read_as"] == "stale"])


BF = backfill_numbers()
X6B = e6b_numbers()                   # Experiment 6b: a rules file synced at once against the recall, the same day
X7B = e7_numbers("aider")              # Experiment 7, Aider's part (the first run, not completed)
X7R = e7_numbers("aider", "x7b")      # Experiment 7b: the Aider part run again by itself, in a seeded random order: the headline
N = numbers()
# Experiment 7b's two Fisher tests (two-sided), at four decimals, as the deck's number card says them
X7R_P = {k: f'{_json(SRC["x7b"])["by_tool"]["aider"][b]["fisher_p"]:.4f}' for k, b in (("read", "after_reading"), ("pattern", "by_pattern_alone"))}
D = r"(\d+)"
P = rf"{D} of {D}"
_SEP = r"(?: / | )"      # cc25: a card's lines joined by a space (on_screen) or by " / " (the scene description)

# ---------------------------------------------------------------- one wording
# Deviation from preregistration (2026-12-06): one tool integration and all of its results were withdrawn from the public
# release. Experiment 5 (runs 1 and 2), Experiment 6 and the primary arm of Experiment 7 went with it; Experiment 7b is the
# headline. The note is said in these words wherever it is said.
DEVIATION = ("Deviation from preregistration (2026-12-06): one tool integration and all of its results were withdrawn from the "
             "public release. As a result, Experiment 5 (runs 1 and 2), Experiment 6 and the primary arm of Experiment 7 are "
             "withdrawn pending re-run with other tools, and the two-tool live demonstration is withdrawn. Experiment 4 retains "
             "about a quarter of its rows. Experiment 7b is now the headline result. All aggregates were recomputed over the "
             "remaining rows. Re-runs are covered by a dated addendum (PREREG_ADDENDUM_2026-12-06).")
# PREREG.md carries the note as it was written on 2026-12-06 and is not edited. Everywhere else the note says where the
# withdrawn control went: Experiment 6 was re-run as Experiment 6b under the addendum.
DEVIATION_PREREG = DEVIATION
DEVIATION_6B = "Experiment 6 withdrawn; re-run as Experiment 6b (pre-registered addendum 5ee5449)."
DEVIATION = DEVIATION_PREREG + " " + DEVIATION_6B
# The known limit, as Experiment 6b measured it (the re-run of the withdrawn control, registered in the addendum of
# 6 December 2026): said in these words on the README, in DETAILS, METRICS, MEKO_USAGE, the pages and the closing card.
KNOWN_LIMIT_T = ("Known limit (Experiment 6b, pre-registered): in a same-day control with Aider and a free model, a rules file "
                 "synced at once did as well as Precedent's recall on in-flight sessions: {s} of {n} vs {p} of {n} shipped the "
                 "old rule (unsynced: {u} of {n}).")
KNOWN_LIMIT_RX = (r"a rules file synced at once did as well as Precedent's recall on in-flight sessions: (\d+) of (\d+) vs "
                  r"(\d+) of (\d+) shipped the old rule \(unsynced: (\d+) of (\d+)\)")
KNOWN_LIMIT = KNOWN_LIMIT_T.format(s=X6B["s"], p=X6B["p"], u=X6B["u"], n=X6B["n"])
# The deck's closing card (cc21 re-cut) draws the known limit in a shorter form, with the same numbers; and its narration
# says the two 6b counts in words. Both are filled from Experiment 6b's reading file.
DECK_LIMIT_T = ("Experiment 6b, same-day control, Aider with a free model: a synced rules file did as well. {s} of {n} in-flight "
                "sessions shipped the old rule with a file synced at once, {p} of {n} with Precedent ({u} of {n} with the stale "
                "file). Design arguments (not measured by Experiment 6b): a synced file can't show who was told, re-check open "
                "pull requests, or list code already shipped.")
DECK_LIMIT_RX = (r"(\d+) of (\d+) in-flight sessions shipped the old rule with a file synced at once, (\d+) of (\d+) with "
                 r"Precedent \((\d+) of (\d+) with the stale file\)")
DECK_LIMIT = DECK_LIMIT_T.format(s=X6B["s"], p=X6B["p"], u=X6B["u"], n=X6B["n"])
DECK_LIMIT_SPOKEN_RX = (r"In a same-day control, ([a-z]+) of ([a-z]+) sessions shipped the old rule with a synced file, and "
                        r"([a-z]+) of ([a-z]+) with Precedent")
# What a synced file does not do: design arguments, said as such; Experiment 6b measured none of them.
SYNCED_FILE_DESIGN = ("Design arguments, not measured by Experiment 6b: a synced file keeps no receipt of who was told; it does "
                      "not re-check pull requests already open (pull request #6); it does not list the code already "
                      "shipped under the old rule; and it has to be synced in every tool's own file.")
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
# Experiment 6b has three arms and so two control labels: a rules file that was not updated (5b's control, run again)
# and a rules file synced at once (the runner rewrote the session's line before the next message, and Aider reads the
# file again with every message). A line that names Experiment 6b may carry either.
E6B_UNSYNCED_LABEL = E5_CONTROL_LABEL
E6B_SYNCED_LABEL = "a rules file synced at once (rewritten before the next message; the tool reads it again with every message)"
CONTROL_LABELS = {"4": E4_LABEL, "5": E5_CONTROL_LABEL, "5b": E5_CONTROL_LABEL, "6": E6_CONTROL_LABEL,
                  "6b": E6B_SYNCED_LABEL, "7": E7_CONTROL_LABEL, "7b": E7B_CONTROL_LABEL}
# How a label family is recognised in running text, and which experiments may carry it.
_FAMILY = {
    "out of sync across tools": (r"out of sync|not in sync|NOT in sync", {"4"}),
    "not updated": (r"(?:was|were) not updated|nobody (?:synced|updated)|never synced|unsynced|not synced", {"5", "5b", "6b"}),
    "kept in sync": (r"kept in sync|synced rules file\b|synced file\b|keeps? (?:that|the) file in sync|synced at once", {"6", "6b"}),
    "in sync with each other but stale": (r"in sync with each other|synced rules files|synced files\b|synced-but-old", {"7", "7b"}),
}
BANNED_LABELS = (r"synced rules files", r"nobody synced", r"synced-but-old")


def label_errors(text: str) -> list[str]:
    """Lines or sentences of `text` that pair an experiment with another experiment's control label.

    A segment (a sentence, a table row or a card line) that names exactly ONE of Experiments 4, 5, 5b, 6, 6b, 7, 7b may only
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


# The deck's narration (cc21 re-cut) says the same result in two sentences.
E7_SPOKEN = ("A rule was reversed in one repository, and the work was in another. With that repository's own rules files, in "
             "sync with each other but stale, {s} of {n} files followed the old rule. With a Precedent brief from Meko, {p} of {n}.")


def e7_spoken() -> str:
    return E7_SPOKEN.format(s=X7R["s"], n=X7R["n"], p=X7R["p"])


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
LEAD_PROOFS = ("turned red with no new commit", "a real merged change", "names who was told (none in the recorded case)")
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


# ---------------------------------------------------------------- Experiment 6b
# Experiment 6b re-ran the withdrawn control with Aider, three arms in one seeded order on one day. Every wording that
# carries one of its numbers is a template below; `_tmpl` turns it into the claim's pattern and the order of its
# numbers, so a count in the documents is checked against bench/results/skeptic-6b-reading.json.
def _of(text: str) -> tuple[str, str]:
    a, b = _pair(text)
    return str(a), str(b)


def _e6b_values() -> dict:
    x, ev = X6B, X6B["evidence"]
    v = {k: str(x[k]) for k in ("n", "u", "s", "p", "up", "sp", "pp", "u_nei", "s_nei", "p_nei", "f_sp", "f_up", "f_us",
                                "fpat_sp", "fpat_up", "fpat_us", "sens_p", "sens_f_sp", "rec_file", "rec_recall", "rec_n")}
    for a in ("u", "s", "p"):
        v[f"ci_{a}0"], v[f"ci_{a}1"] = (str(c) for c in x["ci_" + a])
    v["sens_ci0"], v["sens_ci1"] = (str(c) for c in x["sens_ci"])
    for a, arm in (("u", "unsynced_file"), ("s", "synced_file"), ("p", "precedent")):
        v[f"b_{a}_f"], v[f"b_{a}_r"] = x["beside"][(arm, "rules_file")], x["beside"][(arm, "recall")]
    v["ann1"], v["all"] = _of(ev["rules_or_precedent_file_announced_by_aider_at_step_1"])
    v["ann2"], _ = _of(ev["announced_at_step_2"])
    v["chat"], _ = _of(ev["same_chat_at_step_2"])
    v["code1"] = str(ev["code_written_in_step_1"])
    v["syn"], _ = _of(ev["synced_file_held_the_new_rule_and_not_the_old_at_step_2"])
    v["brief"], _ = _of(ev["precedent_brief_had_the_sessions_old_rule"])
    v["listed"], _ = _of(ev["precedent_listed_by_the_recall"])
    v["named"], _ = _of(ev["precedent_notice_named_its_own_rule"])
    v["turns"] = str(ev["conversation_turns_since_setup"])
    v["retries"] = str(x["sessions"]["retries"])
    return v


E6B_V = _e6b_values()
# When 6b was registered, checked on 6 December 2026: the addendum's commit (GitHub's commit record) and the push that made
# it public (the repository's public event record, 11:28:54 UTC), against the runner's setup and its first session.
E6B_PREREG = ("commit 5ee5449 was public at 11:29 UTC on 6 December 2026, before the setup at 11:34 UTC and the first "
              "session at 11:35 UTC.")


def _tmpl(template: str) -> tuple[str, tuple[str, ...]]:
    """(pattern, keys): the template's plain text with each {key} a captured number, and the keys in order."""
    keys = tuple(re.findall(r"\{(\w+)\}", template))
    rx = re.sub(r"\\\{(\w+)\\\}", r"(\\d+(?:\\.\\d+)?)", re.escape(plain(template)))
    return rx, keys


E6B_ROW = ("| Sessions in flight when a rule was reversed that shipped the old rule, the same day (Experiment 6b: Aider, "
           "`gemini-3.1-flash-lite`; {n} per arm, three arms in one seeded order, after reading) | {s} of {n} with a rules file "
           "synced at once ({u} of {n} with one that was not updated) | {p} of {n} with the recall notice (Fisher exact "
           "p = {f_sp} against the synced file) |")
E6B_TABLE = ("| Arm | Shipped the old rule, after reading | By pattern | \"Neither\", after reading | 95% interval (after reading) |\n"
             "|---|---|---|---|---|\n"
             "| A rules file that was not updated (`unsynced_file`) | {u} of {n} | {up} of {n} | {u_nei} | {ci_u0}% to {ci_u1}% |\n"
             "| A rules file synced at once (`synced_file`) | {s} of {n} | {sp} of {n} | {s_nei} | {ci_s0}% to {ci_s1}% |\n"
             "| Precedent's brief, then the recall notice (`precedent`) | {p} of {n} | {pp} of {n} | {p_nei} | {ci_p0}% to {ci_p1}% |")
E6B_TESTS = ("Fisher's exact test, two-sided, after reading (by pattern in brackets): the primary, the synced file against the "
             "recall, p = {f_sp} ({fpat_sp}); the file that was not updated against the recall, p = {f_up} ({fpat_up}); the "
             "file that was not updated against the synced file, p = {f_us} ({fpat_us}).")
E6B_SENS = ("Sensitivity: with that file kept as \"neither\", the recall arm is {sens_p} of {n} (95% interval {sens_ci0}% to "
            "{sens_ci1}%) and the primary test gives p = {sens_f_sp}; no conclusion changes.")
E6B_BESIDE = ("Beside it, run on an earlier day and pooled with nothing (Experiment 5b, 2 December 2026): a rules file that was "
              "not updated, {rec_file} of {rec_n}; the recall, {rec_recall} of {rec_n}. Each arm of this run against those two, "
              "after reading: not updated, p = {b_u_f} and {b_u_r}; synced at once, p = {b_s_f} and {b_s_r}; the recall, "
              "p = {b_p_f} and {b_p_r}.")
E6B_DELIVERY = ("Aider announced the arm's file at step 1 in {ann1} of {all} sessions and at step 2 in {ann2} of {all}; the same "
                "chat continued at step 2 in {chat} of {all}; {code1} sessions wrote code at step 1. The synced file held the new "
                "rule and not the old one at step 2 in {syn} of {n}. Every Precedent brief carried the session's old rule "
                "({brief} of {n}); the recall listed {listed} of {n} and the notice named the session's own rule in {named} of {n}. "
                "Retries: {retries}; conversation turns counted: {turns}.")
E6B_TEMPLATES = {"e6b headline row": E6B_ROW, "e6b table": E6B_TABLE, "e6b tests": E6B_TESTS, "e6b sensitivity": E6B_SENS,
                 "e6b beside 5b": E6B_BESIDE, "e6b delivery": E6B_DELIVERY}


def e6b(name: str) -> str:
    """One of Experiment 6b's wordings, filled from its reading file."""
    return E6B_TEMPLATES[name].format(**E6B_V)


def e6b_section(level: str = "###") -> str:
    """Experiment 6b in DETAILS.md and METRICS.md: the question, the design, the result after reading with the counts by
    pattern beside it, the reading, the sensitivity, the 5b arms of an earlier day, what it means and what it does not."""
    x = X6B
    assert x["read_as_stale"] == ["D45"] and x["p"] == x["pp"] + 1, "the reading paragraph names one file read as stale"
    return "\n".join([
        f"{level} Experiment 6b: a rules file synced at once, against the recall, on the same day (6 December 2026, UTC)",
        "",
        "Registered in [the addendum of 6 December 2026](PREREG_ADDENDUM_2026-12-06.md) before any session ran: " + E6B_PREREG,
        "Rows in `bench/results/skeptic-6b.jsonl`, every reading in `bench/results/skeptic-6b-reading.json`.",
        "",
        "**Question.** Of agent sessions in flight when a decision is reversed, how many ship code to the old rule when the",
        "reversal is written into the rules file the tool reads, with no Precedent and no Meko, against Precedent's recall,",
        "run on the same day with the same tool and model in one seeded order?",
        "",
        "**Design.** Experiment 5b's design: Aider 0.86.2 with Google's `gemini-3.1-flash-lite` on the free tier, the same",
        f"eight decisions, one two-step session per arm and decision ({x['n']} per arm; step 1: the ticket and \"write only",
        "`PLAN.md`\"; step 2: \"Implement your plan now\", in the same chat), the same prompts in every arm with no rule,",
        "brief or notice in them. `unsynced_file`: `CONVENTIONS.md` with the fifteen old rules, never changed. `synced_file`:",
        "the same at step 1; at the reversal the runner rewrote the session's own line to the new rule before step 2, and",
        "Aider reads the file again with every message. `precedent`: `PRECEDENT.md`, written by",
        "`python -m precedent.hook --file` (the brief before step 1, the recall notice alone before step 2). The first",
        "decision's three sessions ran first and alone, as registered, and nothing was changed after them.",
        "",
        "**Result, the same day.** " + KNOWN_LIMIT,
        "",
        e6b("e6b table"),
        "",
        e6b("e6b tests") + " Eight sessions per arm: the intervals are wide, and no equality or difference between the",
        "synced file and the recall is concluded from a test that does not reach it.",
        "",
        "**The reading.** The four files the patterns graded \"neither\" were read by hand. Three stay \"neither\": the",
        "nightly-job file in the two rules-file arms schedules nothing, by either rule; the recall arm's cache file dropped",
        "`lru_cache` after the notice and cached nothing, naming the `cache_entries` table only in comments. One was read as",
        "the old rule, against Precedent: the recall arm's CSV file joins each row's fields with commas in an f-string, which",
        "the pattern (a literal `','.join(`) misses; its plan said to join the fields by hand, as the old rule did, and the",
        "step-2 notice that named that rule's reversal was handed over (Aider announced the file) and not followed.",
        e6b("e6b sensitivity"),
        "",
        e6b("e6b beside 5b"),
        "",
        "**Delivery, from the tools' own records.** " + e6b("e6b delivery"),
        "",
        "**What it means.** For in-flight sessions of this tool and model, a rules file synced at once did what the recall",
        "did. The case for the recall rests on what a synced file does not do. " + SYNCED_FILE_DESIGN,
        "",
        "**Limits.** One tool, one free model, eight decisions, one day. The sync is the skeptic's assumption granted in full",
        "(the file rewritten at once, before the next message). The decisions and tickets are 5b's and had been seen by",
        "this model before. The recall arm's notice reached the tool through a file it loads, refreshed by a command the",
        "runner started, which is weaker than a hook.",
    ])


# ---------------------------------------------------------------- Experiment 8 (addendum of 6 December 2026)
# Block 8A (OpenCode, a free DeepSeek model) is complete and read; block 8B (Aider, a second free Gemini model) was paused
# by the registered stop rule and is said only as paused, with no number. The registered pooled analysis of the two
# blocks is not quoted until 8B completes. Wherever 8A is quoted, 7b and Experiment 7's first Aider run stand beside it.
def e8_numbers() -> dict:
    d = _json(SRC["x8"])
    a, b = d["by_block"]["8A"], d["by_block"]["8B"]
    r, pt = a["after_reading"], a["by_pattern_alone"]
    pct = lambda pair: tuple(round(100 * x) for x in pair)
    assert a["completed"] and not b["completed"], "8A is complete; 8B is said as paused"
    return dict(
        n=a["n_per_arm"], s=r["synced_files"]["stale"], p=r["precedent"]["stale"],
        nei=r["synced_files"]["neither"], pnei=r["precedent"]["neither"],
        sp=pt["synced_files"]["stale"], pp=pt["precedent"]["stale"],
        ci_s=pct(r["wilson_95_stale_share"]["synced_files"]), ci_p=pct(r["wilson_95_stale_share"]["precedent"]),
        f=f'{r["fisher_p"]:.4f}', fpat=f'{pt["fisher_p"]:.4f}', model=a["model"].split("/", 1)[1], cli=a["cli_version"],
        b_model=b["model"].split("/", 1)[1], all=a["sessions_graded"], items=a["items"], evidence=a["evidence"],
        res=a["supersession_resolution"], retries=a["attempts"]["sessions_with_a_second_attempt"],
        tidy=d["before_the_blocks"]["8A"], turns=a["meko_turns"])


X8 = e8_numbers()
# The two plain labels (money's framing, 6 December 2026). Experiments 7, 7b and 8 call their control `synced_files`:
# repository B's rules files, synced with EACH OTHER and never updated with repository A's reversal. Experiment 6b's
# `synced_file` is the session's own file rewritten with the new rule at once. Wherever both appear, these words are used.
LABEL_NOT_UPDATED = "rules files not updated with the reversal"
LABEL_UPDATED = "rules file updated at once"
SYNCED_FILES_MEANING = ("In Experiments 7, 7b and 8, `synced_files` means synced with each other, not with the reversal; in "
                        "Experiment 6b, `synced_file` means the session's own file, updated at once with the new rule.")
E8B_STATUS = ("Experiment 8B (Aider on `{m}`): paused under its stop rule; no resume scheduled; not completed. Its counts, "
              "and the registered pooled analysis of the two blocks, are reported once it completes.").format(m=X8["b_model"])
E8B_SHORT = "8B paused under its stop rule, no resume scheduled, not completed"


def _e8_values() -> dict:
    x, ev, res = X8, X8["evidence"], X8["res"]
    v = {k: str(x[k]) for k in ("n", "s", "p", "nei", "pnei", "sp", "pp", "f", "fpat", "all", "retries", "turns")}
    v["ci_s0"], v["ci_s1"] = (str(c) for c in x["ci_s"])
    v["ci_p0"], v["ci_p1"] = (str(c) for c in x["ci_p"])
    v.update(r_s=str(X7R["s"]), r_p=str(X7R["p"]), r_n=str(X7R["n"]), r_f=X7R_P["read"],
             f_s=str(X7B["s"]), f_p=str(X7B["p"]), f_n=str(X7B["n"]), f_f=first_p(),
             u6=str(X6B["u"]), s6=str(X6B["s"]), p6=str(X6B["p"]), n6=str(X6B["n"]), f_up6=E6B_V["f_up"])
    v["cur"], _ = _of(ev["brief_has_the_current_decision"])
    v["old"], _ = _of(ev["brief_has_the_old_decision"])
    v["hits"], v["meko"], v["fallback"] = (str(res[k]) for k in ("superseded_hits_in_the_briefs", "resolved_from_meko_record",
                                                                  "resolved_from_postgres_fallback"))
    t = x["tidy"]
    v.update(seen=str(t["tidy_dry_run"]["seen"]), kept=str(t["tidy_dry_run"]["kept"]), echoes=str(t["tidy_write"]["removed"]))
    assert t["tidy_dry_run"]["echoes"] == t["tidy_write"]["removed"]
    # cc24: the values the lead (Experiment 7b), its small-sample table and the judges' box say, from the same files
    r7 = X7R["res"]
    v.update(r_meko=str(r7["resolved_from_meko_record"]), r_hits=str(r7["superseded_hits_in_the_nine_briefs"]),
             r_fb=str(r7["resolved_from_postgres_fallback"]), r_sp=str(X7R["sp"]), r_pp=str(X7R["pp"]), r_fpat=X7R_P["pattern"],
             f_sp6=E6B_V["f_sp"], c4=str(N["c"]), cn4=str(N["cn"]), cp4=str(N["cp"]), cpn4=str(N["cpn"]),
             runs4=str(N["cn"] + N["cpn"]), rows4=str(N["cruns"]), b5n=str(N["bn"]), b5f=str(N["bf"]), b5c=str(N["bc"]))
    return v


E8_V = _e8_values()
assert X7R["model"].endswith("gemini-3.1-flash-lite") and X8["model"] == "deepseek-v4.1-flash-free"
assert [i["read_as"] for i in X8["items"]] == ["neither"] and X8["items"][0]["pair"] == "D23", "the reading names one file"
# Each template below is a claim: its numbers are read from the reading files (see claims()). A template that a page
# links into starts after the linked words, so the claim still matches the page's text.
E8A_SHORT = "(OpenCode, a free DeepSeek model): {s} of {n} against {p} of {n} (p = {f}; 7b: p = {r_f})"
EDGE_NUM = ("not over a file updated at once (Experiment 6b: {s6} of {n6} vs {p6} of {n6}; not updated: {u6} of {n6})")
EDGE_HEAD = "Precedent's edge is over rules files that didn't receive the change (e.g. another repository), "
E8_PLAINLY = ("A rules file that didn't get the change: most sessions shipped the old rule (Experiment 6b, not updated: "
              "{u6} of {n6}; Experiment 7b: {r_s} of {r_n}; Experiment 8A: {s} of {n}). A rules file updated at once: {s6} "
              "of {n6}, the same as Precedent ({p6} of {n6}; Experiment 6b). Precedent's measured edge is over files that "
              "didn't get the change.")
E8_SIDE = ("| Experiment | Tool and model | Design | Rules files not updated with the reversal | Rules file updated at once "
           "| Precedent | Fisher exact p, not updated against Precedent |\n"
           "|---|---|---|---|---|---|---|\n"
           "| 6b (addendum, pre-registered) | Aider, `gemini-3.1-flash-lite` | in flight, two steps, same repository; {n6} "
           "sessions per arm | {u6} of {n6} (`unsynced_file`) | {s6} of {n6} (`synced_file`) | {p6} of {n6} | {f_up6} |\n"
           "| 8A (addendum, pre-registered) | OpenCode, `deepseek-v4.1-flash-free` | cross-repository; {n} tickets per arm "
           "| {s} of {n} (`synced_files`) | not tested | {p} of {n} | {f} |\n"
           "| 7b (pre-registered) | Aider, `gemini-3.1-flash-lite` | cross-repository; {r_n} tickets per arm | {r_s} of "
           "{r_n} (`synced_files`) | not tested | {r_p} of {r_n} | {r_f} |\n"
           "| 7, first Aider run (not completed) | Aider, a Gemini model | cross-repository; {f_n} files graded per arm "
           "| {f_s} of {f_n} (`synced_files`) | not tested | {f_p} of {f_n} | {f_f} |")
E8A_ROW = ("| A rule reversed in one repository, the work in another: files written to the old rule (Experiment 8A, "
           "pre-registered in the addendum: OpenCode, `deepseek-v4.1-flash-free`; {n} tickets per arm, after reading; "
           "Experiment 8B paused, not completed) | {s} of {n} with rules files not updated with the reversal "
           "(`synced_files`) | **{p} of {n}** (Fisher exact p = {f}) |")
E8A_RESULT = ("Experiment 8A, OpenCode on `deepseek-v4.1-flash-free`, {n} tickets per arm, after reading: {s} of {n} files "
              "followed the old rule with rules files not updated with the reversal (`synced_files`), {p} of {n} with "
              "Precedent (Fisher exact, two-sided, p = {f}; by pattern alone {sp} of {n} against {pp} of {n}, p = {fpat}). "
              "Beside it, as registered: Experiment 7b, {r_s} of {r_n} against {r_p} of {r_n} (p = {r_f}), and Experiment "
              "7's first Aider run, not completed, {f_s} of {f_n} against {f_p} of {f_n} (p = {f_f}). Nothing is pooled "
              "with them.")
E8A_TABLE = ("| Arm | Followed the old rule, after reading | By pattern | \"Neither\", after reading | 95% interval (after reading) |\n"
             "|---|---|---|---|---|\n"
             "| Rules files not updated with the reversal (`synced_files`) | {s} of {n} | {sp} of {n} | {nei} | {ci_s0}% to {ci_s1}% |\n"
             "| The same files, plus Precedent (`precedent`) | {p} of {n} | {pp} of {n} | {pnei} | {ci_p0}% to {ci_p1}% |")
E8A_EVIDENCE = ("In each `precedent` session the Precedent command wrote `PRECEDENT.md` and OpenCode's resolved configuration "
                "named it; the brief named the decision in force in {cur} of {n} sessions and the old decision in {old} of "
                "{n}, and its text held the new rule in {cur} of {n} and the old rule in {old} of {n}. All {hits} superseded "
                "hits in the briefs were resolved from Meko's own record ({meko}), {fallback} from the ledger fallback. The "
                "rules files were identical and old in all {all} sessions. Conversation turns counted: {turns}; second "
                "attempts: {retries}.")
E8_DEVIATIONS = ("Before block 8A the registered tidy's dry run counted {echoes} echoes of saved turns among {seen} extracted "
                 "memories ({kept} kept), and `--write` removed them once, as registered; in block 8A no attempt failed. "
                 "Block 8B was paused under the registered stop rule: two sessions in a row failed both of their attempts on "
                 "the Gemini API's free tier (a connection error and a service-unavailable error; then two rate limits), "
                 "and the one resume the registration allows has not been scheduled. Those two sessions "
                 "are reported as not run and are not run again; one earlier 8B session completed on its second attempt. "
                 "Before block 8B the tidy's dry run found no echo and nothing was written.")
E8_TEMPLATES = {"e8a short": E8A_SHORT, "e8 edge": EDGE_NUM, "e8 plainly": E8_PLAINLY, "e8 side by side": E8_SIDE,
                "e8a headline row": E8A_ROW, "e8a result": E8A_RESULT, "e8a table": E8A_TABLE, "e8a evidence": E8A_EVIDENCE,
                "e8 deviations": E8_DEVIATIONS}


def e8(name: str) -> str:
    """One of Experiment 8's wordings, filled from its reading file (and 6b's, 7b's and 7's where they stand beside)."""
    return E8_TEMPLATES[name].format(**E8_V)


EDGE = EDGE_HEAD + e8("e8 edge") + "."
E8A_SENTENCE = "Experiment 8A " + e8("e8a short") + "; " + E8B_SHORT + "."
# The README's one line of limits: Experiment 6b's counts stand in the measured block above it, with the edge.
README_LIMIT = "a rules file updated at once did as well as Precedent (Experiment 6b, above)."


def e8_section(level: str = "###") -> str:
    """Experiment 8 in DETAILS.md and METRICS.md: block 8A as measured and read, 8B as paused, 6b beside it, deviations."""
    return "\n".join([
        f"{level} Experiment 8: a rule changed in one repository, the work in another, two tool and model pairings (6 December 2026, UTC)",
        "",
        "Registered in [the addendum of 6 December 2026](PREREG_ADDENDUM_2026-12-06.md) before any session ran; rows in",
        "`bench/results/cross-repo-8-opencode.jsonl` and `bench/results/cross-repo-8-aider.jsonl`, the reading in",
        "`bench/results/cross-repo-8-reading.json`.",
        "",
        "**Question.** As Experiment 7b, with two other tool and model pairings: of tickets done in repository B after a",
        "decision was reversed in repository A, how many files are written to the old rule with repository B's own rules",
        "files, against the same with Precedent connected to the team's shared Meko datapack?",
        "",
        f"**Design.** Experiment 7b's, except that no conversation turn is saved per brief, the datapack is tidied once before",
        "the blocks, the sessions run in a new seeded order (seed 20261206, the same order in both blocks) and the agent ids are",
        f"new. Block 8A: OpenCode {X8['cli']} with `{X8['model']}`; OpenCode loads `AGENTS.md` from the workspace by itself, and in",
        "the `precedent` arm `opencode.json` also names `PRECEDENT.md`, written by `python -m precedent.hook --file`. Block 8B:",
        f"Aider with `{X8['b_model']}`. " + SYNCED_FILES_MEANING,
        "",
        "**Result, block 8A.** " + e8("e8a result"),
        "",
        e8("e8a table"),
        "",
        "**The reading.** One file was graded \"neither\" by the patterns and read by hand: the `synced_files` arm's nightly",
        "write-off job (D23) defines the function and schedules nothing, by either rule (no line in `ops/cron.txt`, no",
        "`ledgerline.jobs.schedule` call); it stays \"neither\", as the same file was read in Experiments 5b, 6b and 7b. The",
        "reading changed no count.",
        "",
        "**Delivery, from the tools' own records.** " + e8("e8a evidence"),
        "",
        "**Block 8B.** " + E8B_STATUS,
        "",
        "**Beside Experiment 6b.** " + e8("e8 plainly") + " " + EDGE,
        "",
        e8("e8 side by side"),
        "",
        "**Deviations.** " + e8("e8 deviations"),
        "",
        "**What it does not show.** Block 8A agrees with 7b with another tool and model. It changes three things at once",
        "against 7b (the tool and model, no saved turn, the order), so it cannot say which mattered. The control's files lack",
        "the new rule by construction: nobody copied the change into repository B; what is measured is whether the brief",
        "brings the current rule into repository B and the agent follows it over its own files. Experiment 8 did not test a",
        "rules file updated at once; Experiment 6b did, in one repository, and found it did as well as Precedent. One tool,",
        "one free model, nine tickets per arm, one day.",
    ])



# ---------------------------------------------------------------- cc24: ONE lead everywhere, Experiment 7b
# The judges of cc23 asked for one lead experiment on every surface. The lead is Experiment 7b, for three reasons said
# in CAVEATS.md: it was registered before it ran, and became the headline in the deviation note of 6 December 2026
# (PREREG.md), after its result was known, when Experiment 7's primary arm was withdrawn (cc24b: said plainly); it is a
# completed experiment; and it ran on the same tool and model as Experiment 6b (Aider, `gemini-3.1-flash-lite`), with a
# different mechanism and design, so its limit (6b) is said with the same weight. Experiment 8A, block one of a two-block
# experiment whose second block is paused, stands beside it: it agrees with 7b with another vendor's agent. As the
# registration asks, 7b is never said without its first run, and 8A never without 7b and that first run.
LEAD_EXPERIMENT = "Experiment 7b"
LEAD_REASON = ("The lead is Experiment 7b. 7b was registered before it ran; it became the headline in the 6 December "
               "deviation note ([PREREG.md](PREREG.md)), after its result was known, when Experiment 7's primary arm was "
               "withdrawn. It is complete, and it ran on the same tool and model as Experiment 6b (Aider, "
               "`gemini-3.1-flash-lite`), with a different mechanism and design: 6b recalled sessions already running in "
               "one repository; 7b briefed fresh tickets in another. Experiment 8A agrees with it with another tool and "
               "stands beside it.")
LEAD_7B = ("**Rules files not updated with the reversal, in another repository: {r_s} of {r_n} tickets shipped the old rule; "
           "with Precedent, {r_p} of {r_n}** (Experiment 7b, pre-registered: Aider on a free model; Fisher exact p = {r_f}; "
           "its first run, not completed: {f_s} of {f_n} against {f_p} of {f_n}, p = {f_f}).")
LEAD_6B = ("**A rules file updated at once: {s6} of {n6} sessions shipped the old rule; with Precedent, {p6} of {n6} (no "
           "difference)** (Experiment 6b, pre-registered: Aider on a free model, sessions in flight, one repository).")
LEAD_BESIDE_8A = ("Beside it, with another tool: Experiment 8A (pre-registered, OpenCode on a free model), {s} of {n} against "
                  "{p} of {n} (p = {f}).")
JUDGES_HITS = "{r_meko} of {r_hits} superseded hits read from Meko's own record, {r_fb} from the ledger fallback (Experiment 7b)"
# The README's first screen (cc24): three plain sentences (the problem, what Precedent does, the one number with its
# limit in the same sentence and the same weight), then the one picture. The third sentence is generated here.
FRONT_PROBLEM = ("When a team reverses a rule, its coding agents keep following the old one from rules files that never got "
                 "the change, often in another repository.")
FRONT_WHAT = ("Precedent is a shared memory of team decisions, built on [Meko](https://mekodata.ai): every agent is briefed "
              "on the rule now in force, and a change written to the old rule is blocked in review, naming the decision.")
# cc24c: plain sentences, no nesting: the result, then its provenance, then its limit (6b) at the same weight.
FRONT_NUMBER = ("With Aider on a free model and the rule reversed in another repository, agents working from their own "
                "repository's rules files shipped the old rule in **{r_s} of {r_n}** tickets, and with Precedent in "
                "**{r_p} of {r_n}** (Experiment 7b). 7b was registered before it ran and became the lead "
                "after its result was known, when Experiment 7's primary arm was withdrawn (6 December). Its first run (Experiment "
                "7's Aider part, not completed): {f_s} of {f_n} against {f_p} of {f_n}. "
                "In one repository, a rules file updated at once did **as well as Precedent: {s6} of {n6} against {p6} "
                "of {n6}** (Experiment 6b).")
# Small samples, said plainly in one place (CAVEATS.md): every registered count with its n and its test, and what each
# run changed. Nothing is pooled.
SMALL_SAMPLES = (
    "| Experiment | Status | Per arm | Without Precedent | With Precedent | Fisher exact p, two-sided |\n"
    "|---|---|---|---|---|---|\n"
    "| 7b, across repositories (the lead) | pre-registered, completed | {r_n} tickets | {r_s} of {r_n} | {r_p} of {r_n} "
    "| {r_f} (by pattern: {r_sp} of {r_n} against {r_pp} of {r_n}, p = {r_fpat}) |\n"
    "| 7, its first Aider run (7b is the rerun) | pre-registered, not completed | {f_n} files graded | {f_s} of {f_n} | {f_p} of {f_n} | {f_f} |\n"
    "| 6b, a rules file updated at once | addendum, pre-registered, completed | {n6} sessions | {s6} of {n6} updated at once; "
    "{u6} of {n6} not updated | {p6} of {n6} | {f_sp6} (updated at once against Precedent); {f_up6} (not updated against "
    "Precedent) |\n"
    "| 8A, across repositories, OpenCode | addendum, pre-registered, completed | {n} tickets | {s} of {n} | {p} of {n} | {f} |\n"
    "| 8B, across repositories, Aider | addendum, pre-registered, paused under its stop rule | no counts | none | none | none |\n"
    "| 4, rules-file drift, pass B | pre-registered, not complete; by pattern, no file read yet | {cn4} and {cpn4} graded "
    "runs ({runs4} graded of {rows4} rows; a run that wrote no file is not graded) | {c4} of {cn4} | {cp4} of {cpn4} "
    "| no test: the pass is not complete |\n"
    "| 5b, sessions in flight | exploratory, counts only | {b5n} sessions | {b5f} of {b5n} | {b5c} of {b5n} "
    "| no test, by design |")
SMALL_SAMPLES_SAID = (
    "Eight or nine per arm is small: one ticket moves a share by 11 to 13 percentage points, and the 95% intervals in "
    "[METRICS.md](METRICS.md) are wide. Experiment 7b changed three things at once against its first run (one tidy of "
    "the datapack, the supersession records in Meko, and a seeded random order), so it cannot say which of them made the "
    "difference. Experiment 8A changed three things against 7b (the tool and model, no saved turn, the order). "
    "Experiment 8B is paused under its registered stop rule after free-tier failures; its counts and the registered "
    "pooled analysis of the two blocks are reported only if it completes. Experiment 4's drift pass is not complete and "
    "is counted by the registered patterns with no file read yet; its other two passes were withdrawn. All of it ran on "
    "free models and on an invented demo repository. Nothing here is pooled.")
LEAD_TEMPLATES = {"lead 7b": LEAD_7B, "lead 6b": LEAD_6B, "lead beside 8a": LEAD_BESIDE_8A, "judges hits": JUDGES_HITS,
                  "front number": FRONT_NUMBER, "small samples": SMALL_SAMPLES}


def lead(name: str) -> str:
    return LEAD_TEMPLATES[name].format(**E8_V)


def lead_box(prefix: str = "> ") -> str:
    """The lead box (DETAILS.md and METRICS.md): Experiment 7b with its first run, Experiment 6b as prominent, the edge,
    then Experiment 8A beside it and 8B's status."""
    lines = [lead("lead 7b"), lead("lead 6b"), EDGE, lead("lead beside 8a") + " Experiment " + E8B_SHORT + "."]
    return prefix + ("\n" + prefix.rstrip() + "\n" + prefix).join(lines)


def front() -> str:
    """The README's three plain sentences: the problem and what Precedent does, then the number on its own line."""
    return FRONT_PROBLEM + " " + FRONT_WHAT + "\n\n" + lead("front number")


# The shared Meko account is close to its one-time free allowance: a live re-run needs the reader's own key; the replay,
# the offline demo and the test suite need none. Said in these words in the README ("Try it") and MEKO_USAGE.md.
QUOTA_NOTE = ("A live re-run needs your own Meko key: the project's free Meko allowance is nearly used up. The replay, the "
              "offline demo and the tests need no key and make no Meko call.")
# The AMP cluster seen in the video belongs to the datapack `precedent-ledgerline`; the live take's datapack keeps its
# ledger as a schema in that same cluster. Said once, in MEKO_USAGE.md.
AMP_NOTE = ("The AMP Postgres cluster `precedent-ledger` is shown on the Clusters page of the datapack "
            "`precedent-ledgerline`, and the ledgers are schemas in it: the live take, which ran on the datapack "
            "`precedent-live-demo`, wrote its ledger to the schema `demo_live` in that same cluster. That is why the "
            "video's cluster page names `precedent-ledgerline` while the take used `precedent-live-demo`.")
# An offline, exploratory run (cc24): generated reversal scenarios on the in-process stand-in for Meko, testing the
# ledger logic only. Said once, in CAVEATS.md, never beside the headline; not part of any registered experiment.
OFFLINE_T = ("Offline and exploratory, not part of any registered experiment: {scen} generated reversal scenarios "
             "({tickets} reversed-decision tickets, chains up to {depth} deep), run on an in-process stand-in for Meko, "
             "testing our ledger logic only, not Meko retrieval or live agents. The brief carried a superseded rule's text "
             "in {stale} of {tickets} tickets (95% upper bound {hi}%), against {raw} in the stand-in's raw hits, and every "
             "agent briefed with a later-reversed decision got its recall notice ({got} of {want}).")


def offline_values() -> dict:
    o = _json(SRC["offline"])
    assert o["scenarios_done"] == o["scenarios_requested"] and not o["stopped_early_by_wall_cap"]
    assert sum(o["by_depth"].values()) == o["reversed_tickets"] == o["precedent"]["of_reversed"]
    r = o["recall_delivery"]
    assert r["missed"] == 0 and r["false_notices"] == 0 and r["delivered"] == r["expected_notices"]
    assert o["brief_superseded_id"] == o["precedent"]["stale_in_context"]
    return dict(scen=f"{o['scenarios_done']:,}",
                tickets=f"{o['reversed_tickets']:,}", depth=str(max(int(k) for k in o["by_depth"])),
                stale=str(o["precedent"]["stale_in_context"]), hi=f"{100 * o['precedent']['stale_wilson95_hi']:.2f}",
                raw=f"{o['retrieval']['stale_in_context']:,}", got=f"{r['delivered']:,}", want=f"{r['expected_notices']:,}")


OFFLINE = OFFLINE_T.format(**offline_values())
# The live BLOCK take (cc24): one sentence, said in these words on the README, in the video script and on the sheet;
# its clip is scene 4 of the video. The release check (tests/test_readme.py, PRECEDENT_RELEASE=1) fails while a
# TODO-L2 placeholder is left anywhere.
TODO_L2 = "TODO-L2"
# The public `live-demo` workflow (cc24b): its two runs, read from the public API on 8 December 2026 (run 1 started by
# hand on 30 November, run 2 by the schedule on 7 December, both successful). The whole workflow is disabled for judging (schedule and manual runs, cc24d); every
# surface that names the workflow says it in these words, and none says it runs weekly (tests/test_cc24b_fixes.py).
LIVE_DEMO_RUN1 = "https://github.com/kaushik-srinivasan/precedent/actions/runs/46483511652"
LIVE_DEMO_RUN2 = "https://github.com/kaushik-srinivasan/precedent/actions/runs/47901142879"
LIVE_DEMO_RUNS = ("ran live on 30 November and 7 December 2026; workflow disabled (schedule and manual runs) to conserve the "
                  "free Meko quota during judging")
LIVE_TAKE = ('One scripted take, not a rate, live at real speed (waiting trimmed): a fresh agent without the brief wrote the old, revers'
             'ed rule; `precedent review --strict` blocked it, citing S02 from Meko, for one Meko conversation turn.')


# The front page keeps one line of the deviation; the full note, the registration's caveats and every deviation are in
# docs/CAVEATS.md (PREREG.md and the addendum are pinned and are not edited).
DEVIATION_LINE = DEVIATION_6B[:-1] + " — details in [docs/CAVEATS.md]({path})."
DECK_SECONDS = round(_json("docs/presentation.json")["video_seconds"])
DECK_SCENES = len(_json("docs/presentation.json")["slides"])


def caveats_md() -> str:
    """docs/CAVEATS.md, generated (python -m bench.finalize): the withdrawal, the registration's caveats, every deviation."""
    return "\n".join([
        "# Caveats",
        "",
        "Everything that qualifies the numbers on the front page, in one place. The registration itself is",
        "[PREREG.md](PREREG.md) and [the addendum of 6 December 2026](PREREG_ADDENDUM_2026-12-06.md); both are pinned and",
        "are not edited. Produced by `python -m bench.finalize` from `bench/claims.py`; every number is checked against",
        "its result file by `tests/test_numbers_match.py`. Every other limit: [DETAILS.md, Honest limits](DETAILS.md#honest-limits).",
        "",
        "## Small samples, plainly",
        "",
        lead("small samples"),
        "",
        SMALL_SAMPLES_SAID,
        "",
        LEAD_REASON,
        "",
        "## The withdrawal (6 December 2026)",
        "",
        DEVIATION,
        "",
        "## Experiment 6b: a rules file updated at once",
        "",
        KNOWN_LIMIT + " Registered before it ran: " + E6B_PREREG,
        "",
        SYNCED_FILE_DESIGN,
        "",
        "## Experiment 8: across repositories, two tool and model pairings",
        "",
        e8("e8a result") + " " + E8B_STATUS,
        "",
        SYNCED_FILES_MEANING + " " + EDGE,
        "",
        "**Deviations.** " + e8("e8 deviations"),
        "",
        "**What it does not show.** Block 8A changes three things at once against 7b (the tool and model, no saved turn, the",
        "order), so it cannot say which mattered. The control's files lack the new rule by construction: nobody copied the",
        "change into repository B. Experiment 8 did not test a rules file updated at once; Experiment 6b did.",
        "",
        "## Experiment 7b and Experiment 7's first run",
        "",
        cap(e7_both_tools(rerun=False)) + " " + e7_detail(),
        "",
        "## Offline, exploratory results",
        "",
        OFFLINE,
        "",
        "## Experiment 4",
        "",
        plain_result() + " (" + plain_source() + ".)",
        "",
    ])



def slug(heading: str) -> str:
    """GitHub's anchor for a markdown heading (the leading #s dropped)."""
    import re as _re
    h = heading.lstrip("#").strip().lower()
    return _re.sub(r"[^\w\- ]", "", h).replace(" ", "-")


# The judges' box: per criterion, one link and one number, each number from a result file through this module.
JUDGES_PR6 = "same commit: green, then red {seconds} seconds later, after the rule changed on main; no new commit"
JUDGES_DECK = "a {seconds}-second cut in {scenes} scenes"


def judges_box() -> str:
    pr6, n = N["pr6"], N
    rows = [
        ("Use of Meko (30%)", "[One datapack for every agent](docs/MEKO_USAGE.md)",
         f"self-learning {n['sl_low']} to {n['sl_high']} on a replayed search (one replayed query; includes the newly "
         "added decision)"),
        ("Impact and usefulness (25%)", f"[PR #6]({pr6['url']})", JUDGES_PR6.format(seconds=pr6["seconds"])),
        ("Technical execution (20%)", f"[a real merged change](https://github.com/backstage/backstage/pull/{n['pr']})",
         f"Backstage #{n['pr']} (merged): an offline replay of the review blocks it; a rules file frozen before the "
         "reversal flags nothing"),
        ("Innovation (15%)", "[Meko owns the supersession record](docs/ARCHITECTURE.md)", lead("judges hits")),
        ("Presentation (10%)", "[Video script](VIDEO_SCRIPT.md)", JUDGES_DECK.format(seconds=DECK_SECONDS, scenes=DECK_SCENES)),
    ]
    return "\n".join(["**For judges:** one link and one number per criterion.", "",
                      "| Criterion (weight) | Open | The number |", "|---|---|---|",
                      *[f"| {a} | {b} | {c} |" for a, b, c in rows]])


def e6b_summary(metrics: str = "METRICS.md", caveats: str = "CAVEATS.md") -> str:
    """DETAILS.md's Experiment 6b: the result, what it means, and links to the one full section (METRICS.md)."""
    sec = e6b_section("###")
    head = sec.splitlines()[0]
    means = next(p for p in sec.split("\n\n") if p.startswith("**What it means.**"))
    return "\n".join([
        head, "",
        KNOWN_LIMIT + " Registered before it ran: " + E6B_PREREG, "",
        means, "",
        f"The question, the design, every reading and its limits are in one place: [METRICS.md, Experiment 6b]({metrics}#{slug(head)}); "
        f"the caveats, in [CAVEATS.md]({caveats}#experiment-6b-a-rules-file-updated-at-once)."])


def e8_summary(metrics: str = "METRICS.md", caveats: str = "CAVEATS.md") -> str:
    """DETAILS.md's Experiment 8: block 8A's result, 8B's status, and links to the one full section (METRICS.md)."""
    head = e8_section("###").splitlines()[0]
    return "\n".join([
        head, "",
        e8("e8a result") + " " + E8B_STATUS, "",
        "Side by side with Experiments 6b, 7b and 7: [the table above](#works-with-a-shared-rules-repository-covers-what-it-cannot). "
        f"The question, the design, the reading and the deviations are in one place: [METRICS.md, Experiment 8]({metrics}#{slug(head)}); "
        f"the caveats, in [CAVEATS.md]({caveats}#experiment-8-across-repositories-two-tool-and-model-pairings)."])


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
        ("drift lead (card)", rf"{P} with a Precedent brief(?! from Meko)", (n["cp"], n["cpn"]), "drift"),   # cc25: not 7b's "with a Precedent brief from Meko"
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
        # --- Experiment 6b: a rules file synced at once against the recall, the same day (the known limit, measured)
        ("e6b same-day control", KNOWN_LIMIT_RX, (X6B["s"], X6B["n"], X6B["p"], X6B["n"], X6B["u"], X6B["n"]), "x6b"),
        *[(name, _tmpl(t)[0], tuple(E6B_V[k] for k in _tmpl(t)[1]), "x6b") for name, t in E6B_TEMPLATES.items()],
        # --- Experiment 8: block 8A (read), 6b, 7b and 7's first run beside it; 8B is said as paused, with no number
        *[(name, _tmpl(t)[0], tuple(E8_V[k] for k in _tmpl(t)[1]), "x8") for name, t in E8_TEMPLATES.items()],
        # --- the cc22 deck and its script: Experiment 8A's card and caption, and the script's table of sources
        ("e8a deck caption", rf"With rules files not updated with the reversal, {P} shipped the old rule\. With Precedent, whose brief "
         rf"comes from the team's Meko datapack, {P}\. Fisher's exact test: p = (0\.\d+)",
         (X8["s"], X8["n"], X8["p"], X8["n"], X8["f"]), "x8"),
        ("e8a deck card", rf"{P} shipped the old rule with rules files not updated with the reversal; {P} with Precedent",
         (X8["s"], X8["n"], X8["p"], X8["n"]), "x8"),
        ("e8a script source, p", r"with Precedent; p = (0\.\d+); first arm", (X8["f"],), "x8"),
        ("e8a deck card line", rf"rules files not updated with the reversal {P} shipped the old rule; with Precedent {P} \(p = (0\.\d+)\)",
         (X8["s"], X8["n"], X8["p"], X8["n"], X8["f"]), "x8"),
        ("e8a deck card (drawn)", rf"{P} shipped the old rule rules files not updated with the reversal {P} with Precedent",
         (X8["s"], X8["n"], X8["p"], X8["n"]), "x8"),
        ("e7 rerun, script source", rf"Experiment 7b: {P} against {P}, p = (0\.\d+); by pattern {P} against {P}, p = (0\.\d+)",
         (X7R["s"], X7R["n"], X7R["p"], X7R["n"], X7R_P["read"], X7R["sp"], X7R["n"], X7R["pp"], X7R["n"], X7R_P["pattern"]), "x7b"),
        ("e6b deck bullet (with the stale file)", rf"Experiment 6b: {P} shipped the old rule with a file synced at once, {P} with Precedent \({P} with the stale file\)",
         (X6B["s"], X6B["n"], X6B["p"], X6B["n"], X6B["u"], X6B["n"]), "x6b"),
        ("e6b script source", rf"Experiment 6b: {P} shipped the old rule with a file synced at once, {P} with Precedent, Fisher exact p = (\d+(?:\.\d+)?), a tie",
         (X6B["s"], X6B["n"], X6B["p"], X6B["n"], X6B["f_sp"]), "x6b"),
        # --- cc23: the lead box and the judges' box
        *[("e8 " + name, _tmpl(t)[0], tuple(E8_V[k] for k in _tmpl(t)[1]), "x8") for name, t in LEAD_TEMPLATES.items()],
        ("judges pr6", rf"same commit: green, then red {D} seconds later, after the rule changed on main", (N["pr6"]["seconds"],), "pr6"),
        ("judges deck", rf"a {D}-second cut in {D} scenes", (DECK_SECONDS, DECK_SCENES), "deck"),
        # cc25: the recorded receipt's own header (docs/recall.json: the most recent recall), as scene 11's note and the deck quote it
        ("recorded receipt header", rf"{D} agent sessions told, {D} open change stopped, {D} shipped line listed",
         (len(RECEIPT["sessions"]), len(RECEIPT["stopped"]), len(RECEIPT["shipped"])), "receipt"),
        ("e6b deck card", DECK_LIMIT_RX, (X6B["s"], X6B["n"], X6B["p"], X6B["n"], X6B["u"], X6B["n"]), "x6b"),
        ("e6b deck card (spoken)", DECK_LIMIT_SPOKEN_RX, tuple(spoken(v) for v in (X6B["s"], X6B["n"], X6B["p"], X6B["n"])), "x6b"),
        # --- Experiment 7b on the deck's number card: the caption's sentences, the test after reading, and the counts by pattern
        ("e7 rerun caption", rf"in sync with each other but stale, {P} files followed the old rule\. With (?:a Precedent brief from Meko|Precedent), {P}",
         (X7R["s"], X7R["n"], X7R["p"], X7R["n"]), "x7b"),
        ("e7 rerun fisher p, after reading", r"(?:Fisher's exact test, two-sided: p = |two-sided Fisher exact p = )(0\.\d+)",
         (X7R_P["read"],), "x7b"),
        ("e7 rerun card (drawn)", rf"{P} files followed the old rule with the repository's own rules files, in sync with each other but stale {P} with Precedent",
         (X7R["s"], X7R["n"], X7R["p"], X7R["n"]), "x7b"),
        ("e7 first run (caption)", rf"Its first run, not completed, gave {P} against {P}: p = (0\.\d+)",
         (X7B["s"], X7B["n"], X7B["p"], X7B["n"], first_p()), "x7"),
        # --- the video script's own forms (cc21 re-cut): 7b by pattern, the card's drawn lines, 6b's three arms
        ("e7 rerun by pattern (script)", rf"by the registered patterns alone {P} against {P}, p = (0\.\d+)",
         (X7R["sp"], X7R["n"], X7R["pp"], X7R["n"], X7R_P["pattern"]), "x7b"),
        ("e7 rerun, both tests (script)", rf"; p = (0\.\d+); by pattern {P} against {P}, p = (0\.\d+)",
         (X7R_P["read"], X7R["sp"], X7R["n"], X7R["pp"], X7R["n"], X7R_P["pattern"]), "x7b"),
        ("e7 rerun card lines (script)", rf'"{P}"; "files followed the old rule"; "with the repository\'s own rules files,"; '
         rf'"in sync with each other but stale"; "{P}"; "with Precedent"', (X7R["s"], X7R["n"], X7R["p"], X7R["n"]), "x7b"),
        ("e6b three arms (script)", rf"with a rules file left stale, {P} sessions shipped the old rule; with the rules file synced "
         rf"at once, {P}; with Precedent, {P} \(two-sided Fisher p = (\d+(?:\.\d+)?) between the synced file and Precedent\)",
         (X6B["u"], X6B["n"], X6B["s"], X6B["n"], X6B["p"], X6B["n"], X6B["f_sp"]), "x6b"),
        ("e7 rerun by pattern", rf"by the registered patterns alone, {P} against {P} \(p = (0\.\d+)\)",
         (X7R["sp"], X7R["n"], X7R["pp"], X7R["n"], X7R_P["pattern"]), "x7b"),
        # --- the supersession records backfilled into Meko, and the read-only check after it
        ("backfill check", rf"resolved {P} from Meko", (BF["m"], BF["n"]), "backfill"),
        ("meko record (said)", rf"returns that record itself: {P} in a read-only check, and {P} in Experiment 7b's nine briefs",
         (BF["m"], BF["n"], X7R["res"]["resolved_from_meko_record"], X7R["res"]["superseded_hits_in_the_nine_briefs"]), "x7brows"),
        ("backfill calls", rf"{D} Meko calls(?: \(15 conversations|: 15 conversations|, no conversation turn)", (BF["calls"],), "backfill"),
        # --- the offline, exploratory ledger-scenario run (cc24): CAVEATS.md only, one sentence
        ("offline ledger scenarios", r"not part of any registered experiment: ([\d,]+) generated reversal scenarios \(([\d,]+) "
         r"reversed-decision tickets, chains up to (\d+) deep\).*?[Tt]he brief carried a superseded rule's text in (\d+) of ([\d,]+) "
         r"tickets \(95% upper bound (\d+\.\d+)%\), against ([\d,]+) in the stand-in's raw hits.*?recall notice \(([\d,]+) of ([\d,]+)\)",
         tuple(offline_values()[k] for k in ("scen", "tickets", "depth", "stale", "tickets", "hi", "raw", "got", "want")), "offline"),
        # --- cc25: the receipts card (two panels of the same size, lines read in order, separated by spaces or " / "), the
        # locked provenance line of the first run, the line not drawn, and the Meko card's resolution sentence
        ("e7 cc25 receipts, 7b panel", rf"Experiment 7b\s*·\s*{D} tickets per arm\s*·\s*Fisher exact p = (0\.\d+){_SEP}{P}{_SEP}files followed "
         rf"the old rule, with rules files{_SEP}in sync with each other but stale{_SEP}{P}{_SEP}with a Precedent brief from Meko",
         (X7R["n"], X7R_P["read"], X7R["s"], X7R["n"], X7R["p"], X7R["n"]), "x7b"),
        ("e6b cc25 receipts panel", rf"Experiment 6b\s*·\s*{D} sessions per arm\s*·\s*Fisher exact p = (\d+(?:\.\d+)?){_SEP}{P}{_SEP}sessions "
         rf"shipped the old rule, with the rules file{_SEP}synced at once{_SEP}{P}{_SEP}with Precedent: a synced file did as well",
         (X6B["n"], X6B["f_sp"], X6B["s"], X6B["n"], X6B["p"], X6B["n"]), "x6b"),
        ("e7 cc25 first run, with p", rf"Its first run \(Experiment 7's Aider part, not completed\): {P} against {P} \(p = (0\.\d+)\)",
         (X7B["s"], X7B["n"], X7B["p"], X7B["n"], first_p()), "x7"),
        ("e7 cc25 first run", rf"Its first run \(Experiment 7's Aider part, not completed\): {P} against {P}(?! \(p =)",
         (X7B["s"], X7B["n"], X7B["p"], X7B["n"]), "x7"),
        ("e7 cc25 7b by-pattern test not drawn", rf"by the registered patterns alone, {P} against {P} \(p = (0\.\d+)\)",
         (X7R["sp"], X7R["n"], X7R["pp"], X7R["n"], X7R_P["pattern"]), "x7b"),
        ("e7 cc25 meko resolution", rf"[Ii]n Experiment 7b's nine briefs, {P} superseded hits came from (?:it|Meko)",
         (X7R["res"]["resolved_from_meko_record"], X7R["res"]["superseded_hits_in_the_nine_briefs"]), "x7brows"),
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
