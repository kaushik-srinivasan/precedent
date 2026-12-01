"""Numbers said in the video script, the deck, the README and the submission sheet equal the result files.

Every number-bearing phrase must match a claim in bench/claims.py, whose values are read from
bench/results/*.json(l) and docs/metrics.json (the test count from `pytest --collect-only -q`).
A number edited by hand fails here: either its phrase now carries the wrong value, or the
phrase no longer matches and the number stands without a source.
"""
import json
from pathlib import Path

import pytest

from bench import claims

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "VIDEO_SCRIPT.md"
DECK = ROOT / "docs" / "presentation.json"
SHEET = ROOT.parent / "SUBMISSION.md"      # kept beside the repository, not in it
N = claims.N


def check(text, tracked, must):
    found, problems = claims.audit(text, tests=claims.collected_tests(), tracked=tracked)
    assert not problems, "\n".join(problems)
    missing = set(must) - {f["claim"] for f in found}
    assert not missing, f"no phrase found for: {sorted(missing)}"
    return found


def test_result_files_agree_with_each_other():
    h = json.loads((ROOT / "docs" / "metrics.json").read_text("utf-8"))["headline"]
    assert (N["rows_rf"], N["rows_rc"], N["rows_n"]) == (N["rfp"], N["rcp"], 2 * N["rn"]), "recall5.jsonl against recall5-reading.json"
    assert (h["R5T_FILE"], h["R5T_REC"], h["R5T_N"], h["R5T_RAW"]) == (N["rf"], N["rc"], N["rn"], N["rfp"])
    assert (h["R5_FILE"], h["R5_REC"], h["R5_N"], h["R5_RAW"]) == (N["r1f"], N["r1c"], N["r1n"], N["r1fp"])
    assert (h["DR_STALE"], h["DR_N"], h["DR_PREC"], h["DR_PREC_N"]) == (N["a"], N["an"], N["ap"], N["apn"])
    assert (h["DRC_STALE"], h["DRC_N"], h["DRC_PREC"], h["DRC_PREC_N"], h["DRC_RUNS"]) == (N["c"], N["cn"], N["cp"], N["cpn"], N["cruns"])
    assert (h["OSS_PULL"], h["OSS_DAYS"], h["OSS_N"], h["OSS_FROZEN"]) == (N["pr"], N["days"], N["found"], N["frozen"])
    assert N["verdict"] == "block" and h["OSS_VERDICT"] == "blocked"
    assert h["A_STUFFED"] == h["A_PREC"], "'in both arms' is said of the baseline: the two arms must be equal"


def test_video_script_numbers():
    check(SCRIPT.read_text("utf-8"), claims.TRACKED_ALL,
          ["e5 rules file, after reading", "e5 recall", "e5 by pattern", "e5 against", "drift, both passes (said)",
           "drift table, first pass", "drift table, second pass", "backstage pull request", "backstage days",
           "backstage frozen rules file", "test count", "up-to-date file baseline", "backstage calendar days"])


def test_deck_numbers():
    deck = json.loads(DECK.read_text("utf-8"))
    seen = set()
    for s in deck["slides"]:
        text = " ".join([s["caption"], s["description"], *s["on_screen"]])
        found = check(text, claims.TRACKED_ALL, [])
        assert s["numbers"] == found, f"slide {s['slide']}: the listed numbers are not the ones in its text"
        seen |= {f["claim"] for f in found}
    assert {"e5 rules file, after reading", "e5 recall (card)", "e5 by pattern", "e5 hook fired", "drift, first pass",
            "drift, second pass", "backstage pull request", "backstage days", "test count",
            "up-to-date file baseline"} <= seen
    assert deck["tests"] == claims.collected_tests()
    assert len(deck["slides"]) == deck["pages"] and (ROOT / "docs" / "presentation.pdf").exists()


def test_readme_numbers():
    check((ROOT / "README.md").read_text("utf-8"), claims.TRACKED_DOCS,
          ["e5 README row", "e5 recall (README)", "drift README row", "backstage pull request", "backstage days",
           "backstage frozen rules file", "test count", "up-to-date file baseline"])


def test_submission_sheet_numbers():
    if not SHEET.exists():
        pytest.skip("SUBMISSION.md is kept outside the repository")
    check(SHEET.read_text("utf-8"), claims.TRACKED_DOCS,
          ["e5 rules file, after reading", "e5 recall", "e5 by pattern", "e5 hook run (sheet)", "drift, first pass",
           "drift, second pass (sheet)", "backstage pull request", "backstage days", "compliance", "prompt cost",
           "up-to-date file baseline"])


COUNT_FILES = ("README.md", "docs/DETAILS.md", "docs/METRICS.md", "VIDEO_SCRIPT.md", "docs/presentation.json")


def test_every_mention_of_the_suite_size_and_of_the_day_count():
    """Every "N tests" and every "6xx days" in the six documents is the collected count or the computed day count."""
    n = claims.collected_tests()
    files = [ROOT / f for f in COUNT_FILES] + ([SHEET] if SHEET.exists() else [])
    said = {}
    for path in files:
        found, problems = claims.audit(path.read_text("utf-8"), tests=n, tracked=claims.TRACKED_COUNTS,
                                       only=claims.COUNT_CLAIMS)
        assert not problems, path.name + ":\n" + "\n".join(problems)
        said[path.name] = {f["claim"] for f in found}
    for name in ("README.md", "DETAILS.md", "VIDEO_SCRIPT.md", "presentation.json"):
        assert {"test count", "backstage days"} <= said[name], (name, said[name])
    # a stale count in any of them is caught
    details = (ROOT / "docs" / "DETAILS.md").read_text("utf-8")
    assert f"{n} tests" in details
    assert claims.audit(details.replace(f"{n} tests", f"{n - 15} tests", 1), tests=n,
                        tracked=claims.TRACKED_COUNTS, only=claims.COUNT_CLAIMS)[1]
    assert claims.audit(details.replace(f"{N['days']} full days", f"{N['days']} days"), tests=n,
                        tracked=claims.TRACKED_COUNTS, only=claims.COUNT_CLAIMS)[1], "a bare day count went unnoticed"


def test_backstage_days_are_computed_once_from_the_two_timestamps():
    oss = json.loads((ROOT / "bench" / "results" / "oss-catch.json").read_text("utf-8"))
    a, b = oss["reversal"]["merged_at"], oss["change"]["merged_at"]
    assert a.endswith("Z") and b.endswith("Z"), "both timestamps are UTC"
    assert N["days"] == claims.full_days(a, b) == N["days_in_file"], "full 24-hour days between the two merges"
    assert N["cal_days"] == claims.calendar_days(a, b) and 0 <= N["cal_days"] - N["days"] <= 1
    details = claims.plain((ROOT / "docs" / "DETAILS.md").read_text("utf-8"))
    deck = json.loads(DECK.read_text("utf-8"))
    card = " ".join(t for s in deck["slides"] for t in s["on_screen"])
    for stamp in (N["reversed_utc"], N["merged_utc"]):
        assert stamp in details, f"DETAILS.md does not show {stamp}"
        assert stamp in card, f"no card of the video shows {stamp}"
    assert f"{N['days']} full days" in details and f"{N['days']} full days" in card


def test_demo_page_lead_numbers():
    """The lead of the guided demo page (docs/index.html) carries the Experiment 5 numbers and the baseline."""
    import re
    html = (ROOT / "docs" / "index.html").read_text("utf-8")
    lead = html[html.index('<p class="pitch">'):html.index("</p>", html.index('<p class="num">'))]
    assert "{{" not in lead
    text = re.sub(r"<[^>]+>", "", lead)
    check(text, claims.TRACKED_ALL, ["e5 rules file, after reading", "e5 recall", "up-to-date file baseline"])
    assert "already mid-task" in text and "pull requests already open" in text


def test_what_is_said_about_the_live_clip_is_what_its_transcript_says():
    """Tools, models and ledger backend named in the script, the README and the sheet come from the transcript."""
    live = json.loads((ROOT / "demo" / "transcripts" / "two_tools_live.json").read_text("utf-8"))
    a, b = live["tools"]["tool_a"], live["tools"]["tool_b"]
    script = SCRIPT.read_text("utf-8")
    for part in (a["tool"].split(" (")[0], a["model"], b["tool"].split(" CLI")[0], b["model"]):
        assert part in script, f"VIDEO_SCRIPT.md does not name {part}"
    in_postgres = "Postgres" in live["store"]["ledger"].split(".")[0]
    said = "the ledger was in Meko's Postgres" in script
    assert said == in_postgres, "the script's sentence about the clip's ledger differs from the transcript"
    cut = live["clip"]["cut"]
    assert len(cut) <= 1 and live["clip"]["speed_changes"] == "none"
    assert f"{cut[0]['seconds']} s" in script and f"{live['clip']['starts_after_start_signal']} s" in script
    assert live["clip"]["block_at_seconds"] < 30 and 30 <= live["clip"]["seconds"] <= 45
    for path in [ROOT / "README.md", ROOT / "docs" / "DETAILS.md"] + ([SHEET] if SHEET.exists() else []):
        text = claims.plain(path.read_text("utf-8"))
        assert "SQLite" in text and "Postgres" in text, f"{path.name}: says where the ledger runs in both cases"


def test_test_count_is_the_collected_count():
    n = claims.collected_tests()
    h = json.loads((ROOT / "docs" / "metrics.json").read_text("utf-8"))["headline"]
    assert h["TESTS"] == n, "run bench.finalize with --tests set to the collected count"
    assert f"{n} offline tests" in (ROOT / "README.md").read_text("utf-8")


def test_a_number_edited_by_hand_is_caught():
    text = SCRIPT.read_text("utf-8")
    n = claims.collected_tests()
    for old, new in ((f"{N['rf']} of {N['rn']} shipped", f"{N['rf'] - 1} of {N['rn']} shipped"),
                     (f"{N['days']} full days", f"{N['days'] + 1} full days"),
                     (f"{N['days']} full days", f"{N['days']} days"),
                     (f"#{N['pr']}", f"#{N['pr'] + 1}"),
                     (f"{n} offline tests", f"{n - 7} offline tests"),
                     (f"{N['c']} of {N['cn']} tickets", f"{N['c']} from {N['cn']} tickets, or 40 of 60")):
        assert old in text, old
        assert claims.audit(text.replace(old, new), tests=n)[1], f"'{old}' -> '{new}' went unnoticed"
