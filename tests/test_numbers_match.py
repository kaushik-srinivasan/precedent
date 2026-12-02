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
          ["e5 rules file, after reading", "e5 recall", "e5 by pattern", "e5 against", "backstage pull request",
           "backstage days", "backstage frozen rules file", "up-to-date file baseline",
           "backstage calendar days", "e5b replication"])


def test_deck_numbers():
    deck = json.loads(DECK.read_text("utf-8"))
    seen = set()
    for s in deck["slides"]:
        text = " ".join([s["caption"], s["description"], *s["on_screen"]])
        found = check(text, claims.TRACKED_ALL, [])
        assert s["numbers"] == found, f"slide {s['slide']}: the listed numbers are not the ones in its text"
        seen |= {f["claim"] for f in found}
    assert {"e5 rules file, after reading", "e5 recall (card)", "e5 by pattern", "e5 hook fired",
            "backstage pull request", "backstage days", "up-to-date file baseline"} <= seen
    assert "tests" not in deck, "the deck carries no suite size: adding a test must not force a rebuild"
    assert len(deck["slides"]) == deck["pages"] and (ROOT / "docs" / "presentation.pdf").exists()


def test_readme_numbers():
    check((ROOT / "README.md").read_text("utf-8"), claims.TRACKED_DOCS,
          ["e5 README row", "e5 recall (README)", "drift README row", "backstage pull request", "backstage days",
           "backstage frozen rules file", "test count", "up-to-date file baseline", "e5b replication"])


def test_submission_sheet_numbers():
    if not SHEET.exists():
        pytest.skip("SUBMISSION.md is kept outside the repository")
    check(SHEET.read_text("utf-8"), claims.TRACKED_DOCS,
          ["e5 rules file, after reading", "e5 recall", "e5 by pattern", "e5 second run (sentence)",
           "e5 first run (sentence)", "drift, first pass", "drift, second pass (sheet)", "backstage pull request",
           "backstage days", "no-context baseline", "prompt cost", "up-to-date file baseline"])


COUNT_FILES = ("README.md", "docs/DETAILS.md", "docs/METRICS.md", "VIDEO_SCRIPT.md", "docs/presentation.json")


def test_every_mention_of_the_suite_size_and_of_the_day_count():
    """Every "N tests" and every "6xx days" in the six documents is the collected count or the computed day count.
    The video script and the deck carry the day count and no suite size."""
    n = claims.collected_tests()
    files = [ROOT / f for f in COUNT_FILES] + ([SHEET] if SHEET.exists() else [])
    said = {}
    for path in files:
        found, problems = claims.audit(path.read_text("utf-8"), tests=n, tracked=claims.TRACKED_COUNTS,
                                       only=claims.COUNT_CLAIMS)
        assert not problems, path.name + ":\n" + "\n".join(problems)
        said[path.name] = {f["claim"] for f in found}
    for name in ("README.md", "DETAILS.md", "VIDEO_SCRIPT.md", "presentation.json"):
        assert "backstage days" in said[name], (name, said[name])
    for name in ("README.md", "DETAILS.md"):      # where bench.finalize writes the count
        assert "test count" in said[name], (name, said[name])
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


def test_experiment_5b_is_said_as_measured_and_always_called_exploratory():
    """Experiment 5b (Aider, a Gemini model): the numbers are the rows' and the reading's, the one sentence that
    states them says "exploratory" and its sessions per arm, and it is in the README, DETAILS, METRICS, the video
    script and the deck. No significance is claimed for it anywhere."""
    import re
    reading = json.loads((ROOT / "bench" / "results" / "recall5-reading.json").read_text("utf-8"))["second_family"]
    rows = claims.second_family_rows()
    assert len(rows) == 2 * N["bn"] == N["b_rows"] and reading["n_per_arm"] == N["bn"] >= 5
    for arm, pat, read in (("rules_file", N["bfp"], N["bf"]), ("recall", N["bcp"], N["bc"])):
        mine = [r for r in rows if r["arm"] == arm]
        assert len(mine) == N["bn"] and len({r["pair"] for r in mine}) == N["bn"]
        assert sum(r["outcome"] == "stale" for r in mine) == pat == reading["by_pattern_alone"][arm]["stale"]
        assert sum(r["read_as"] == "stale" for r in mine) == read == reading["after_reading"][arm]["stale"]
        # only a change the pattern grades "neither" is read, as registered
        assert all(r["read_as"] == r["outcome"] or r["outcome"] == "neither" for r in mine)
    for r in rows:      # every row says what ran and how the notice arrived
        assert r["tool"] == "aider" and r["tool_version"] == N["b_version"] and r["model"].endswith(N["b_model"])
        assert r["delivery_path"] and r["runner_prepended_notice"] is False and r["exploratory"] is True
    assert {(i["arm"], i["pair"]) for i in reading["items"]} == {(r["arm"], r["pair"]) for r in rows if r["outcome"] == "neither"}
    assert "fisher_p" not in json.dumps(reading), "no test is reported for the exploratory replication"
    sentence = claims.e5b_sentence()
    assert sentence.startswith("exploratory replication") and f"{N['bn']} sessions per arm" in sentence
    deck = " ".join(" ".join([x["caption"], x["description"]]) for x in json.loads(DECK.read_text("utf-8"))["slides"])
    texts = {"README.md": (ROOT / "README.md").read_text("utf-8"), "DETAILS.md": (ROOT / "docs" / "DETAILS.md").read_text("utf-8"),
             "VIDEO_SCRIPT.md": SCRIPT.read_text("utf-8"), "presentation.json": deck}
    for name, text in texts.items():
        assert sentence.lower() in claims.plain(text).lower(), f"{name} does not carry the Experiment 5b sentence"
    metrics = claims.plain((ROOT / "docs" / "METRICS.md").read_text("utf-8"))
    part = metrics[metrics.index("Experiment 5b: exploratory replication with a second agent family"):metrics.index("Fifteen reversed decisions")]
    assert "no significance test" in part and not re.search(r"Fisher|p [<=] 0", part)
    assert f"| {N['bn']} | {N['bfp']} | {N['bf']} | {N['b_file_ci'][0]}% to {N['b_file_ci'][1]}% |" in part
    assert f"| {N['bn']} | {N['bcp']} | {N['bc']} | {N['b_rec_ci'][0]}% to {N['b_rec_ci'][1]}% |" in part
    # a count edited by hand is caught
    script = SCRIPT.read_text("utf-8")
    old = f"shipped in {N['bf']} of {N['bn']} with a rules file"
    assert old in script and claims.audit(script.replace(old, f"shipped in {N['bf'] + 1} of {N['bn']} with a rules file"))[1]


def test_the_video_and_the_deck_carry_no_suite_size():
    """The suite's size is in README.md and DETAILS.md, where `bench.finalize --tests` writes it, and nowhere on
    screen: a card that showed it had to be re-rendered every time a test was added."""
    import re
    deck = json.loads(DECK.read_text("utf-8"))
    texts = {"VIDEO_SCRIPT.md": SCRIPT.read_text("utf-8"),
             "presentation.json": " ".join(" ".join([s["caption"], s["description"], *s["on_screen"]]) for s in deck["slides"])}
    for name, text in texts.items():
        said = re.findall(claims.TRACKED_COUNTS.split("|")[0], claims.plain(text))
        assert not said, f"{name} states a suite size: {said}"
    # and one written in by hand has no source there
    assert claims.audit(texts["VIDEO_SCRIPT.md"] + " The code has 177 offline tests.")[1]


def test_test_count_is_the_collected_count():
    n = claims.collected_tests()
    h = json.loads((ROOT / "docs" / "metrics.json").read_text("utf-8"))["headline"]
    assert h["TESTS"] == n, "run bench.finalize with --tests set to the collected count"
    assert f"{n} offline tests" in (ROOT / "README.md").read_text("utf-8")


def test_a_number_edited_by_hand_is_caught():
    text = SCRIPT.read_text("utf-8")
    n = claims.collected_tests()
    readme = (ROOT / "README.md").read_text("utf-8")
    assert f"{n} offline tests" in readme
    assert claims.audit(readme.replace(f"{n} offline tests", f"{n - 7} offline tests"), tests=n,
                        tracked=claims.TRACKED_DOCS)[1], "a suite size edited by hand in the README went unnoticed"
    for old, new in ((f"{N['rf']} of {N['rn']} shipped", f"{N['rf'] - 1} of {N['rn']} shipped"),
                     (f"{N['days']} full days", f"{N['days'] + 1} full days"),
                     (f"{N['days']} full days", f"{N['days']} days"),
                     (f"#{N['pr']}", f"#{N['pr'] + 1}"),
                     (f"{N['stuffed']} of {N['applicable']} in both arms", f"{N['stuffed'] + 1} of {N['applicable']} in both arms"),
                     (f"{N['rfp']} of {N['rn']} by pattern alone", f"{N['rfp']} from {N['rn']} by pattern alone, or 12 of 15")):
        assert old in text, old
        assert claims.audit(text.replace(old, new), tests=n)[1], f"'{old}' -> '{new}' went unnoticed"


# ---------------------------------------------------------------- every "N of 15", with the run it is from
OF15_FILES = ("docs/METRICS.md", "docs/DETAILS.md", "README.md", "VIDEO_SCRIPT.md")


def of15_units(path, text=None):
    """The units a number is read in: a table row, list item or paragraph of a document; a slide of the deck."""
    text = path.read_text("utf-8") if text is None else text
    if path.suffix == ".json":
        return [(None, " ".join([s["caption"], s["description"], *s["on_screen"]])) for s in json.loads(text)["slides"]]
    return claims.md_units(text)


def of15_files():
    return [ROOT / f for f in OF15_FILES] + [DECK] + ([SHEET] if SHEET.exists() else [])


def test_every_n_of_15_is_sourced_and_experiment_5_carries_its_run_label():
    """METRICS, DETAILS, README, SUBMISSION, VIDEO_SCRIPT, the deck: no "N of 15" stands outside a known phrase,
    and an Experiment 5 number carries the numbers of the run its label names."""
    seen = {}
    for path in of15_files():
        found, problems = claims.audit_of15(of15_units(path))
        assert not problems, path.name + ":\n" + "\n".join(problems)
        assert found, path.name
        seen[path.name] = {f["claim"] for f in found}
    for name, claimed in seen.items():      # the hook-delivered run is said everywhere Experiment 5 is
        assert "Experiment 5, second run" in claimed, (name, sorted(claimed))
    for name in ["METRICS.md", "DETAILS.md"] + (["SUBMISSION.md"] if SHEET.exists() else []):
        assert "Experiment 5, first run" in seen[name], name
    for name in ("README.md", "VIDEO_SCRIPT.md", "presentation.json"):   # the first run is not a headline anywhere
        assert "Experiment 5, first run" not in seen[name], name


def test_the_metrics_headline_carries_the_hook_delivered_run():
    r = claims.run_numbers()
    metrics = (ROOT / "docs" / "METRICS.md").read_text("utf-8")
    head = metrics[metrics.index("## Headline"):metrics.index("## The question")]
    rows = [claims.plain(x) for x in head.splitlines() if x.startswith("|") and (claims.RUN2 in x or claims.RUN1 in x)]
    assert len(rows) == 2 and claims.RUN2 in rows[0] and claims.RUN1 in rows[1], rows
    assert rows[0].index(claims.RUN2) < rows[0].index(" of ") and claims.RUN1 not in rows[0]
    for row, k in zip(rows, (2, 1)):
        n = r[k]["n"]
        assert f"{r[k]['file']} of {n} after reading, {r[k]['filep']} of {n} by pattern" in row, row
        assert f"{r[k]['rec']} of {n} with the recall notice" in row, row
    assert r[2]["file"] != r[1]["file"], "the two runs differ, which is why each number names its run"
    template = (ROOT / "bench" / "METRICS.template.md").read_text("utf-8")
    assert "13 of 15" not in template[:template.index("## The question")], "the headline is filled in, not typed"
    # in the body each run has its own heading, and the heading carries the label
    for label in (claims.RUN1, claims.RUN2):
        assert f"#### {claims.cap(label)}" in metrics, label


def test_a_hand_edit_of_an_n_of_15_or_of_its_run_label_is_caught():
    r = claims.run_numbers()
    metrics, readme = ROOT / "docs" / "METRICS.md", ROOT / "README.md"
    details, script = ROOT / "docs" / "DETAILS.md", SCRIPT
    edits = [
        # the first run's number under the second run's label, and the other way round
        (metrics, f"{r[2]['file']} of 15 after reading", f"{r[1]['file']} of 15 after reading", "has"),
        (metrics, f"{r[1]['file']} of 15 after reading", f"{r[2]['file']} of 15 after reading", "has"),
        # a label taken away, in a row and from a section heading
        (readme, claims.RUN2, "Claude Code", "no run label"),
        (metrics, f"#### {claims.cap(claims.RUN1)}", "#### An earlier run", "no run label"),
        (details, claims.cap(claims.RUN1) + ":", "Before that:", ""),
        # the labels swapped
        (script, claims.RUN2, claims.RUN1, "first run"),
        # numbers of other experiments
        (metrics, "| Before write-back | 14 of 15 |", "| Before write-back | 13 of 15 |", "write-back"),
        (readme, f"**{N['cp']} of {N['cpn']}**", f"**{N['cp'] + 1} of {N['cpn']}**", "drift"),
        (details, f"{N['fc_ret']} of {N['fc_n']} with", f"{N['fc_ret'] - 1} of {N['fc_n']} with", ""),
        # a number in a sentence no phrase knows
        (details, "## Licence", "In 9 of 15 cases it was fine.\n\n## Licence", "no source"),
    ]
    for path, old, new, expect in edits:
        text = path.read_text("utf-8")
        assert old in text, (path.name, old)
        problems = claims.audit_of15(of15_units(path, text.replace(old, new, 1)))[1]
        assert problems and expect in " ".join(problems), f"{path.name}: '{old}' -> '{new}' gave {problems}"
    deck = DECK.read_text("utf-8")
    assert claims.audit_of15(of15_units(DECK, deck.replace(f"{r[2]['file']} of 15", f"{r[1]['file']} of 15")))[1]


# ---------------------------------------------------------------- "14 of 145" and "0 of 145": two baselines, one wording each
BASELINE_FILES = ("README.md", "docs/METRICS.md", "docs/DETAILS.md", "VIDEO_SCRIPT.md", "docs/presentation.json",
                  "docs/index.html", "bench/demo.template.html")


def baseline_text(path):
    import re
    text = path.read_text("utf-8")
    return re.sub(r"<[^>]+>", "", text) if path.suffix == ".html" else text


def test_the_two_baselines_are_always_labelled():
    """Wherever "N of 145" stands it is inside one of the two sentences of bench/claims.py, with that baseline's numbers."""
    files = [ROOT / f for f in BASELINE_FILES] + ([SHEET] if SHEET.exists() else [])
    said = {}
    for path in files:
        found, problems = claims.audit_baselines(baseline_text(path))
        assert not problems, path.name + ":\n" + "\n".join(problems)
        said[path.name] = {f["baseline"] for f in found}
    assert claims.baseline_none() == f"{N['none']} of {N['applicable']} decision checks failed with no shared context; {N['prec']} of {N['applicable']} with Precedent"
    assert claims.baseline_file() == f"against a complete, up-to-date rules file: {N['stuffed']} of {N['applicable']} in both arms (a tie)"
    for name in ("README.md", "METRICS.md", "DETAILS.md", "VIDEO_SCRIPT.md", "presentation.json", "index.html"):
        assert "up-to-date rules file" in said[name], name
    for name in ["METRICS.md", "DETAILS.md", "index.html"] + (["SUBMISSION.md"] if SHEET.exists() else []):
        assert said[name] == {"no shared context", "up-to-date rules file"}, (name, said[name])
    template = (ROOT / "bench" / "demo.template.html").read_text("utf-8")
    assert "{{BASE_FILE}}" in template and f"of {N['applicable']}" not in template, "the page's lead is filled from claims.py"
    # a hand edit is caught: the label dropped, a number changed, a bare number added
    details = (ROOT / "docs" / "DETAILS.md").read_text("utf-8")
    none, both = f"{N['none']} of {N['applicable']}", f"{N['stuffed']} of {N['applicable']}"
    for old, new in ((f"{both} in both arms (a tie)", f"{both} in both arms"),
                     (f"{none} decision checks failed with no shared context", f"{none} with no shared context"),
                     (f"{none} decision checks failed", f"{N['none'] - 1} of {N['applicable']} decision checks failed"),
                     ("## Licence", f"Agents broke {none} decisions.\n\n## Licence")):
        assert old in details, old
        assert claims.audit_baselines(details.replace(old, new, 1))[1], f"'{old}' -> '{new}' went unnoticed"
