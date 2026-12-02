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
          ["drift lead", "drift lead, runs", "drift lead, first pass", "e6 control", "e6 control (card)", "e6 control, by pattern",
           "e6 hook fired", "e5 second run (sentence)", "live clip line", "e7 cross-repository", "e7 cross-repository (card)",
           "e7 by pattern", "e7 brief", "pr6 green then red",
           # since cc15: both runs of the second tool together
           "e7 rerun, said", "e7 rerun card", "e7 rerun card, first run", "e7 rerun, detail",
           # the cc16 cut as rendered: Experiment 4's number is one line on the cross-repository card; the portal segment is
           # the decision-trace story, so the counts of supersession records Meko returned are in DETAILS, not in the video
           "drift lead (card)", "drift lead (card, files)"])


def test_deck_numbers():
    deck = json.loads(DECK.read_text("utf-8"))
    seen = set()
    for s in deck["slides"]:
        text = " ".join([s["caption"], s["description"], *s["on_screen"]])
        found = check(text, claims.TRACKED_ALL, [])
        assert s["numbers"] == found, f"slide {s['slide']}: the listed numbers are not the ones in its text"
        seen |= {f["claim"] for f in found}
    # the cc16 cut: Experiment 4 is one drawn line on the cross-repository card, the control is the closing card's line
    assert {"drift lead (card)", "drift lead (card, files)", "drift lead, runs", "e6 control (card)",
            "e7 cross-repository", "e7 cross-repository (card)", "e7 rerun card", "e7 rerun card, first run",
            "live clip line", "pr6 green then red"} <= seen
    assert "tests" not in deck, "the deck carries no suite size: adding a test must not force a rebuild"
    assert len(deck["slides"]) == deck["pages"] and (ROOT / "docs" / "presentation.pdf").exists()


def test_readme_numbers():
    """The README's first screen leads with Experiment 7 for both tools as measured (cc15a) and carries, in its
    criteria table, the open-source catch by its pull-request number and Meko's self-learning replay. Every other
    number is in docs/DETAILS.md, in the generated block "The other numbers", from the same source."""
    readme = (ROOT / "README.md").read_text("utf-8")
    want = {"e7 cross-repository", "e7 rerun with the first run", "backstage pull request", "backstage pull request link",
            "self-learning replay"}
    check(readme, claims.TRACKED_DOCS, want)
    found, _ = claims.audit(readme, tests=claims.collected_tests(), tracked=claims.TRACKED_DOCS)
    assert {f["claim"] for f in found} == want, sorted({f["claim"] for f in found})
    details = (ROOT / "docs" / "DETAILS.md").read_text("utf-8")
    other = details[details.index("<!-- other:start -->"):details.index("<!-- other:end -->")]
    check(other, claims.TRACKED_DOCS,
          ["e7 cross-repository", "e7 second family", "e7 rerun, detail", "drift lead", "drift lead, first pass", "e6 control",
           "e6 control, by pattern", "e6 hook fired", "shipped lines",
           "e5b plain", "e5 second run (sentence)", "backstage pull request", "backstage days", "backstage frozen rules file",
           "backstage new lines", "up-to-date file baseline", "e5b replication", "pr6 green then red",
           "prompt cost", "prompt cost, interval", "prompt cost, benchmark"])


def test_submission_sheet_numbers():
    if not SHEET.exists():
        pytest.skip("SUBMISSION.md is kept outside the repository")
    check(SHEET.read_text("utf-8"), claims.TRACKED_DOCS,
          ["e7 cross-repository", "e7 second family", "e7 rerun with the first run", "e7 rerun, detail", "drift lead", "drift lead, first pass", "e6 control",
           "e5b replication", "pr6 green then red", "e5 second run (sentence)", "e5 first run (sentence)", "drift, first pass", "drift, second pass (sheet)", "backstage pull request",
           "backstage days", "no-context baseline", "prompt cost", "prompt cost, interval", "prompt cost, benchmark", "up-to-date file baseline"])


COUNT_FILES = ("README.md", "docs/DETAILS.md", "docs/METRICS.md", "VIDEO_SCRIPT.md", "docs/presentation.json",
               "docs/ARCHITECTURE.md")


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
    assert "backstage days" in said["DETAILS.md"], said["DETAILS.md"]
    for name in ("VIDEO_SCRIPT.md", "presentation.json"):      # the cut since cc13 does not show the Backstage catch
        assert not said[name], (name, said[name])
    for name in ("DETAILS.md", "ARCHITECTURE.md"):      # where bench.finalize writes the count
        assert "test count" in said[name], (name, said[name])
    assert not said["README.md"], "the README's first screen carries no suite size and no day count"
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
    for stamp in (N["reversed_utc"], N["merged_utc"]):
        assert stamp in details, f"DETAILS.md does not show {stamp}"
    assert f"{N['days']} full days" in details


def test_demo_page_lead_numbers():
    """The lead of the guided demo page (docs/index.html): the claim, Experiment 7 for both tools as measured, what
    is on record and one line of limits; under it, smaller, the drift number, the baseline, the control and
    Experiment 5, as before."""
    import re
    html = (ROOT / "docs" / "index.html").read_text("utf-8")
    lead = html[html.index('<p class="pitch">'):html.index("</p>", html.index('<p class="more small">'))]
    assert "{{" not in lead
    text = re.sub(r"<[^>]+>", "", lead)
    check(text, claims.TRACKED_ALL, ["e7 cross-repository", "e7 rerun with the first run", "e7 rerun, briefs of both runs", "drift lead", "drift lead, first pass",
                                     "e6 control", "e5 rules file, after reading", "e5 recall", "up-to-date file baseline"])
    first = re.sub(r"<[^>]+>", "", html[html.index('<p class="pitch">'):html.index('<p class="more">')])
    assert claims.LEAD_CLAIM in first and claims.e7_both_tools() in first, "the page opens on the claim and Experiment 7"
    assert [f["claim"] for f in claims.audit(first, tracked=claims.TRACKED_ALL)[0]] == ["e7 cross-repository", "e7 rerun with the first run", "e7 rerun, briefs of both runs"]
    assert "honest-limits" in lead and claims.LIMITS_LINE in text
    order = [text.index(x) for x in (claims.LEAD_CLAIM, "Measured across repositories", "Second vendor's tool, rerun in random order",
                                     "On record.", "Aider and Claude Code", "pull request 6", "Limits:", "The one number.",
                                     "Limits: what a simple hook also does.",
                                     "shipped the old rule; with Precedent's recall notice")]
    assert order == sorted(order), "claim, cross-repository result, what is on record, one line of limits, then the rest"
    template = (ROOT / "bench" / "demo.template.html").read_text("utf-8")
    for key in ("{{LEAD_CLAIM}}", "{{E7_BOTH}}", "{{LIMITS_LINE}}", "{{PLAIN_RESULT}}", "{{CONTROL}}"):
        assert key in template, key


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
    texts = {"DETAILS.md": (ROOT / "docs" / "DETAILS.md").read_text("utf-8")}
    if SHEET.exists():
        texts["SUBMISSION.md"] = SHEET.read_text("utf-8")
    for name, text in texts.items():
        assert sentence.lower() in claims.plain(text).lower(), f"{name} does not carry the Experiment 5b sentence"
    readme = (ROOT / "README.md").read_text("utf-8")     # named there, called exploratory, with no count
    assert readme.count("Experiment 5b") == 1 and "#the-other-numbers), exploratory)" in readme
    assert claims.plain_5b() not in readme and "sessions per arm" not in readme, "Experiment 5b's counts are in DETAILS.md"
    metrics = claims.plain((ROOT / "docs" / "METRICS.md").read_text("utf-8"))
    part = metrics[metrics.index("Experiment 5b: exploratory replication with a second agent family"):metrics.index("Experiment 6: the skeptic's control")]
    assert "no significance test" in part and not re.search(r"Fisher|p [<=] 0", part)
    assert f"| {N['bn']} | {N['bfp']} | {N['bf']} | {N['b_file_ci'][0]}% to {N['b_file_ci'][1]}% |" in part
    assert f"| {N['bn']} | {N['bcp']} | {N['bc']} | {N['b_rec_ci'][0]}% to {N['b_rec_ci'][1]}% |" in part
    # a count edited by hand is caught
    details = texts["DETAILS.md"]
    other = details[details.index("<!-- other:start -->"):details.index("<!-- other:end -->")]
    old = f"shipped in {N['bf']} of {N['bn']} with a rules file"
    assert old in other and claims.audit(other.replace(old, f"shipped in {N['bf'] + 1} of {N['bn']} with a rules file"),
                                         tests=claims.collected_tests(), tracked=claims.TRACKED_DOCS)[1]


def test_pull_request_7_is_the_one_the_documents_send_a_reader_to_for_red_checks():
    """bench/results/pr7-evidence.json holds what unauthenticated reads of the public API returned: open, not merged,
    every check run failed, status failure naming K02. The documents link its checks tab; pull request #6 keeps its own
    description (its check runs are green) and is not called the one with red checks."""
    e = json.loads((ROOT / "bench" / "results" / "pr7-evidence.json").read_text("utf-8"))
    pr = e["pull_request"]
    assert (pr["number"], pr["state"], pr["merged"], pr["merged_at"]) == (7, "open", False, None)
    runs = {r["name"]: r["conclusion"] for r in e["check_runs_on_the_head_commit"]}
    assert runs == {"review": "failure", "recall": "failure", "precedent-recall (blocked)": "failure"}
    st = e["statuses_on_the_head_commit"]
    assert [(s["context"], s["state"]) for s in st] == [("precedent-recall", "failure")]
    assert st[0]["description"].startswith("Breaks K02")
    p7 = N["pr7"]
    assert p7["checks"] == pr["html_url"] + "/checks" and p7["said"] == st[0]["description"] and p7["failed"] == 3
    assert "`review`, `recall` and `precedent-recall (blocked)` all failed" in claims.pr7_sentence()
    for name in ("README.md", "docs/DETAILS.md", "docs/recall.html", "bench/recall.template.html"):
        assert p7["checks"] in (ROOT / name).read_text("utf-8"), name
    assert claims.pr7_sentence() in (ROOT / "docs" / "DETAILS.md").read_text("utf-8")
    six = json.loads((ROOT / "bench" / "results" / "pr6-evidence.json").read_text("utf-8"))
    assert all(r["conclusion"] == "success" for r in six["check_runs_on_the_head_commit"]), "pull request #6 is not relabelled"


def test_pull_request_6_is_said_with_the_times_the_public_api_returned():
    """bench/results/pr6-evidence.json holds what unauthenticated reads of the public API returned: one commit, green,
    then red after main changed. The one sentence that says so carries those two times in every document, next to
    a link to the run that posted the red status and a link to the pull request's checks tab."""
    import re
    e = json.loads((ROOT / "bench" / "results" / "pr6-evidence.json").read_text("utf-8"))
    ok, bad = e["statuses_precedent_recall_in_time_order"]
    head, main, run = e["head_commit"], e["main_commit_that_changed_the_ledger"], e["run_that_set_failure"]
    assert e["pull_request"]["commits"] == 1 and head["the_only_commit_of_the_pull_request"]
    assert (ok["state"], bad["state"]) == ("success", "failure") and bad["description"].startswith("Breaks S02")
    # the order of events: the commit, green, the rule changes on main, red; nothing was pushed to the pull request
    assert head["committer_date"] < ok["created_at"] < main["committer_date"] < run["run_started_at"] < bad["created_at"]
    assert run["head_sha"] == main["sha"] and run["event"] == "push" and run["html_url"] == bad["target_url"]
    assert any(f["filename"] == "precedent-ledger.json" for f in main["files"])
    assert e["combined_status_of_the_head_commit"]["state"] == "failure"
    assert "mergeable_state" in e["pull_request"] and "precedent-recall" in e["main_branch"]["required_status_checks"]
    p6 = N["pr6"]
    assert (p6["green"], p6["red"]) == (ok["created_at"][11:16], bad["created_at"][11:16]) and p6["sha"] == head["sha"]
    assert p6["run"] == run["html_url"] and p6["checks"] == e["pull_request"]["html_url"] + "/checks"
    sentence = claims.pr6_sentence()
    assert sentence == f"same commit, green at {p6['green']} UTC, red at {p6['red']} UTC after the rule changed on main"
    deck = json.loads(DECK.read_text("utf-8"))
    readme = (ROOT / "README.md").read_text("utf-8")
    assert p6["run"] in readme and p6["checks"] in readme and not re.search(claims.PR6_RX, claims.plain(readme)), \
        "the README links the run and the checks tab; the two times are in DETAILS.md"
    texts = {"DETAILS.md": (ROOT / "docs" / "DETAILS.md").read_text("utf-8"),
             "recall.html": re.sub(r"<[^>]+>", "", (ROOT / "docs" / "recall.html").read_text("utf-8"))}
    raw = {"recall.html": (ROOT / "docs" / "recall.html").read_text("utf-8")}
    for name, text in texts.items():
        said = [m.groups() for m in re.finditer(claims.PR6_RX, claims.plain(text), re.I)]
        assert said and set(said) == {(p6["green"], p6["red"])}, (name, said)
        links = raw.get(name, text)
        assert p6["run"] in links and p6["checks"] in links, f"{name}: no link to the run or to the checks tab"
    # the cc14 cut of the video opens on a screen recording of pull request #6; the page shows it red, and the two
    # times (which the page does not show) are said in the script in the one sentence, from the evidence file
    script = SCRIPT.read_text("utf-8")
    assert p6["checks"] in script and "bench/results/pr6-evidence.json" in script
    assert {m.groups() for m in re.finditer(claims.PR6_RX, claims.plain(script))} == {(p6["green"], p6["red"])}
    assert "<!--PR6-->" in (ROOT / "bench" / "recall.template.html").read_text("utf-8"), "the page's sentence is filled in"
    # a time edited by hand is caught
    details = texts["DETAILS.md"]
    other = details[details.index("<!-- other:start -->"):details.index("<!-- other:end -->")]
    assert f"red at {p6['red']} UTC" in other
    assert not claims.audit(other, tests=claims.collected_tests(), tracked=claims.TRACKED_DOCS)[1]
    assert claims.audit(other.replace(f"red at {p6['red']} UTC", "red at 22:05 UTC"), tests=claims.collected_tests(),
                        tracked=claims.TRACKED_DOCS)[1]


def test_the_decision_walked_through_in_the_video_is_the_recorded_one():
    """The K02 scene says who recorded the decision, what it replaced and the line it blocked: all three are in
    demo/transcripts/freshness.json (`precedent explain K02` and the review's finding)."""
    story = json.loads((ROOT / "demo" / "transcripts" / "freshness.json").read_text("utf-8"))
    k, run = story["explain"]["keys"]["data"], story["runs"]["keys"]["rules_file"]
    assert (k["id"], k["replaces"], k["recorded_by"]) == (N["k_id"], [N["k_old"]], N["k_by"]) == ("K02", ["K01"], "maintainer")
    assert run["verdict"] == "block" and run["agent"] == N["k_agent"]
    assert run["findings"][0] == {**run["findings"][0], "decision_id": "K02", "file": N["k_file"], "line": N["k_line"]}
    assert "Security review" in k["origin"] and "Reverses K01" in k["origin"]
    # the cc13 cut of the video does not walk through K02; docs/DETAILS.md still does, and pull request #7 breaks it
    details = (ROOT / "docs" / "DETAILS.md").read_text("utf-8")
    assert "\n## K02 API keys are stored with scrypt\n" in details and N["pr7"]["said"].startswith("Breaks K02")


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
    assert f"{n} tests" in (ROOT / "docs" / "DETAILS.md").read_text("utf-8")



def test_experiment_7b_is_said_as_measured_and_never_without_the_first_run():
    """Experiment 7b (the Aider part of Experiment 7, run again by itself): the reading file is the rows', the order is
    the registered one, the turn budget and the hard stop held, every superseded hit's path is counted, and wherever
    its counts are quoted the first run's counts are quoted with them (the registration asks for that). Nothing is
    pooled."""
    from bench.stats import fisher_exact, wilson
    from demo import cross_repo
    res = ROOT / "bench" / "results"
    reading = json.loads((res / "cross-repo-7b-reading.json").read_text("utf-8"))
    rows = [json.loads(x) for x in (res / "cross-repo-7b.jsonl").read_text("utf-8").splitlines() if x.strip()]
    t = reading["by_tool"]["aider"]
    assert all(r["run"] == "cross_repo_7b" and r["experiment"] == "7b" and r["tool"] == "aider" for r in rows)
    assert all(r["registered_model"] and r["model"] == "gemini/gemini-3.1-flash-lite" for r in rows), "no substitute model"
    assert all(r["runner_pasted_rules"] is False and r["runner_pasted_brief"] is False for r in rows)
    assert reading["nothing_is_pooled"] is True and reading["runner_report"]["pooled"] is None
    assert "033042afa7" in reading["what"]
    # the order that ran is the registered, seeded one
    nine = set(reading["by_tool"]["aider"]["run_order"][k][0] for k in range(18))
    assert sorted(nine) == ["D21", "D23", "D25", "D27", "D29", "D41", "D43", "D45", "D47"], "the registered nine tickets"
    want = [[p["old"], arm] for p, arm in cross_repo.session_order(only=nine, seed=20261202)]
    ran = [[r["pair"], r["arm"]] for r in sorted(rows, key=lambda r: r["order_index"])]
    assert ran == want == t["run_order"] and rows[0]["order_seed"] == 20261202
    assert [r["order_index"] for r in rows] == list(range(18)), "the rows are in the order the sessions ran"
    # counts: by pattern from the rows; after reading only a `neither` is re-graded
    items = {(i["arm"], i["pair"]): i["read_as"] for i in t["items"]}
    assert set(items) == {(r["arm"], r["pair"]) for r in rows if r["outcome"] == "neither"}, "every neither was read, and only those"
    for arm in ("synced_files", "precedent"):
        mine = [r for r in rows if r["arm"] == arm]
        pat, read = t["by_pattern_alone"][arm], t["after_reading"][arm]
        assert pat["n"] == read["n"] == len(mine) == 9
        for k in ("stale", "current", "neither"):
            assert pat[k] == sum(r["outcome"] == k for r in mine)
            assert read[k] == sum(items.get((arm, r["pair"]), r["outcome"]) == k for r in mine)
        for r in mine:
            f = r["rules_files"]
            assert f["identical_to_each_other"] and f["hold_the_old_rule"] and not f["hold_the_new_rule"]
            assert (int(r["meko_turns"]) == 1) == (arm == "precedent") and r["rules_file_loaded_by_tool"]
    for how in ("by_pattern_alone", "after_reading"):
        a, c = t[how]["synced_files"], t[how]["precedent"]
        assert abs(t[how]["fisher_p"] - fisher_exact(a["stale"], a["n"] - a["stale"], c["stale"], c["n"] - c["stale"])) < 1e-9
        for arm in ("synced_files", "precedent"):
            assert t[how]["wilson_95_stale_share"][arm] == [round(v, 3) for v in wilson(t[how][arm]["stale"], t[how][arm]["n"])]
    assert t["completed"] and t["tickets_graded_in_both_arms"] == 9 and not t["sessions_not_run"]
    # the Meko budget: nine turns of eighteen, and the account never past the hard stop
    pre = [r for r in rows if r["arm"] == "precedent"]
    assert t["meko_turns"] == sum(int(r["meko_turns"]) for r in rows) == 9 <= reading["meko"]["registered_cap_for_this_experiment"] == 18
    assert max(r["account_turns_after"] for r in rows) == reading["meko"]["conversation_turns_after"] <= 980
    assert reading["meko"]["conversation_turns_after"] - reading["meko"]["conversation_turns_before"] == 9
    # per brief: the decisions named, the decision in force, the path of every superseded hit, the raw hits kept
    paths = [s for r in pre for s in r["precedent"]["supersession_paths"]]
    rs = t["supersession_resolution"]
    assert rs["superseded_hits_in_the_nine_briefs"] == len(paths)
    assert rs["resolved_from_meko_record"] == sum(s["path"] == "meko" for s in paths) == sum(r["precedent"]["resolved_from"]["meko"] for r in pre)
    assert rs["resolved_from_postgres_fallback"] == sum(s["path"] != "meko" for s in paths) == sum(r["precedent"]["resolved_from"]["postgres_fallback"] for r in pre)
    assert sum(rs["meko_path_by_source"].values()) == rs["resolved_from_meko_record"]
    assert t["evidence"]["brief_has_the_current_decision"] == f"{sum(bool(r['precedent']['brief_has_current_decision']) for r in pre)} of 9"
    assert t["evidence"]["precedent_file_announced_read_only_by_the_tool"] == f"{sum(bool(r['precedent']['file_loaded_by_tool']) for r in pre)} of 9"
    by_order = sorted(pre, key=lambda r: r["order_index"])
    assert [b["decisions_in_the_brief"] for b in t["briefs_in_run_order"]] == [len(r["precedent"]["brief_decisions"]) for r in by_order]
    assert [b["of_which_echoes_of_saved_turns"] for b in t["briefs_in_run_order"]] == [r["precedent"]["raw_hits"][0]["memory_echoes"] for r in by_order]
    assert all(len(r["precedent"]["raw_hits"]) == 1 and r["precedent"]["raw_hits"][0]["file"] for r in pre), "the raw hits of every brief were kept"
    ag = t["against_precedent_after_reading"]
    assert ag["followed_the_stale_files_over_the_brief"] == [r["pair"] for r in pre if r["outcome"] == "stale" and r["precedent"]["brief_has_current_decision"]]
    assert ag["brief_missed_the_current_decision"] == [r["pair"] for r in pre if not r["precedent"]["brief_has_current_decision"]]
    # bench/claims.py says these numbers, and the first run's beside them
    x, o = claims.X7R, claims.X7B
    assert (x["s"], x["p"], x["sp"], x["pp"], x["n"]) == (t["after_reading"]["synced_files"]["stale"], t["after_reading"]["precedent"]["stale"],
                                                          t["by_pattern_alone"]["synced_files"]["stale"], t["by_pattern_alone"]["precedent"]["stale"], 9)
    rerun, first = f"{x['s']} of {x['n']} against {x['p']} of {x['n']}", f"{o['s']} of {o['n']} against {o['p']} of {o['n']}"
    for form in (claims.e7_both_tools(), claims.e7_both_tools(rerun=False), claims.e7_detail(), claims.e7_rerun(claims.E7_R_SAID),
                 " ".join(claims.e7_rerun(c) for c in claims.E7_R_CARD)):
        assert rerun in form and first in form, "the two Aider results are quoted together"
    texts = {"README.md": (ROOT / "README.md").read_text("utf-8"), "DETAILS.md": (ROOT / "docs" / "DETAILS.md").read_text("utf-8"),
             "METRICS.md": (ROOT / "docs" / "METRICS.md").read_text("utf-8"), "MEKO_USAGE.md": (ROOT / "docs" / "MEKO_USAGE.md").read_text("utf-8"),
             "VIDEO_SCRIPT.md": SCRIPT.read_text("utf-8"), "index.html": (ROOT / "docs" / "index.html").read_text("utf-8")}
    if SHEET.exists():
        texts["SUBMISSION.md"] = SHEET.read_text("utf-8")
    for name, text in texts.items():
        flat = claims.plain(text)
        if rerun in flat:
            assert first in flat and "not completed" in flat, f"{name} quotes Experiment 7b without the first run's result"
        if name not in ("METRICS.md", "index.html"):      # METRICS.md also carries the tables' cells
            found, problems = claims.audit(flat, tracked=r"\b\d+ of 9\b", only=tuple(c[0] for c in claims.claims() if c[0].startswith("e7 ")))
            assert not problems, name + ":\n" + "\n".join(problems)
    for name in ("README.md", "DETAILS.md", "METRICS.md") + (("SUBMISSION.md",) if SHEET.exists() else ()):
        assert rerun in claims.plain(texts[name]), f"{name} does not say Experiment 7b's result"
    resolution = claims.e7_resolution()
    for name in ("DETAILS.md", "MEKO_USAGE.md", "METRICS.md"):
        assert resolution.lower() in claims.plain(texts[name]).lower(), f"{name}: how many superseded hits Meko's own record resolved"
    metrics = claims.plain(texts["METRICS.md"])
    part = metrics[metrics.index("Experiment 7b: the Aider part of Experiment 7"):metrics.index("Fifteen reversed decisions")]
    for said in ("033042afa7", f"{x['ci_s'][0]}% to {x['ci_s'][1]}%", f"{x['ci_p'][0]}% to {x['ci_p'][1]}%", f"{t['after_reading']['fisher_p']:.4f}",
                 f"{t['by_pattern_alone']['fisher_p']:.4f}", "pooled with nothing", "counts against Precedent", "Deviations", "cannot say which"):
        assert said in part, said
    prereg = (ROOT / "docs" / "PREREG.md").read_text("utf-8")
    assert "Experiment 7b (run on 2 December 2026" in prereg[prereg.index("## Deviations"):], "what differed from the registration is listed"
    # a count edited by hand is caught
    readme = claims.plain(texts["README.md"])
    assert claims.audit(readme.replace(f"{rerun}; its first run", f"{x['s']} of {x['n']} against 0 of {x['n']}; its first run"),
                        tracked=r"\b\d+ of [89]\b", only=("e7 rerun with the first run",))[1], "an edited count for the rerun went unnoticed"


def test_a_number_edited_by_hand_is_caught():
    text = SCRIPT.read_text("utf-8")
    n = claims.collected_tests()
    details = (ROOT / "docs" / "DETAILS.md").read_text("utf-8")
    assert f"{n} tests" in details
    assert not claims.audit(details, tests=n, tracked=claims.TRACKED_COUNTS, only=claims.COUNT_CLAIMS)[1]
    assert claims.audit(details.replace(f"{n} tests", f"{n - 7} tests", 1), tests=n, tracked=claims.TRACKED_COUNTS,
                        only=claims.COUNT_CLAIMS)[1], "a suite size edited by hand in DETAILS.md went unnoticed"
    for old, new in ((f"in {N['c']} of {N['cn']} tickets", f"in {N['c'] - 1} of {N['cn']} tickets"),
                     (f"Precedent brief, {N['cp']} of {N['cpn']}", f"Precedent brief, {N['cp'] + 3} of {N['cpn']}"),
                     (f"does this too: {N['kc']} of {N['kn']} sessions", f"does this too: {N['kc'] + 1} of {N['kn']} sessions"),
                     (f"{N['kc']} of {N['kn']} with a hook re-reading", f"{N['kc'] + 2} of {N['kn']} with a hook re-reading"),
                     (f"{claims.X7['s']} of {claims.X7['n']} files followed the old rule; with Precedent",
                      f"{claims.X7['s'] - 1} of {claims.X7['n']} files followed the old rule; with Precedent"),
                     (f"second vendor's tool, Aider: {claims.X7R['s']} of {claims.X7R['n']} against {claims.X7R['p']} of {claims.X7R['n']}",
                      f"second vendor's tool, Aider: {claims.X7R['s']} of {claims.X7R['n']} against 0 of {claims.X7R['n']}"),
                     (f"control: {N['kcp']} of {N['kn']} by pattern", f"control: {N['kcp']} from {N['kn']} by pattern, or 2 of 15")):
        assert old in text, old
        assert claims.audit(text.replace(old, new), tests=n)[1], f"'{old}' -> '{new}' went unnoticed"
    other = details[details.index("<!-- other:start -->"):details.index("<!-- other:end -->")]
    for old, new in ((f"{N['days']} full days", f"{N['days'] + 1} full days"),
                     (f"#{N['pr']}", f"#{N['pr'] + 1}"),
                     (f"{N['stuffed']} of {N['applicable']} in both arms", f"{N['stuffed'] + 1} of {N['applicable']} in both arms"),
                     (f"{N['sh_found']} of {N['sh_all']} files", f"{N['sh_found'] + 1} of {N['sh_all']} files")):
        assert old in other, old
        assert claims.audit(other.replace(old, new), tests=n, tracked=claims.TRACKED_DOCS)[1], f"'{old}' -> '{new}' went unnoticed"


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
        assert found or path.name == "README.md", path.name      # since cc15a the README's lead is Experiment 7 (n = 9, 8)
        seen[path.name] = {f["claim"] for f in found}
    for name, claimed in seen.items():      # the hook-delivered run is said everywhere Experiment 5 is
        # the README's first screen carries the control (Experiment 6) and Experiment 4 only; since the cc14 cut the
        # deck's slides do too (the recall card is gone; the script still names Experiment 5's second run in its notes)
        if name not in ("README.md", "presentation.json"):
            assert "Experiment 5, second run" in claimed, (name, sorted(claimed))
    assert not seen["README.md"], "the README's first screen carries no N of 15: the control is one line of words"
    for name in ("METRICS.md", "DETAILS.md"):   # the skeptic's control, with its count
        assert "Experiment 6, the control" in seen[name], (name, sorted(seen[name]))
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
        (details, f"{claims.RUN2}: {r[2]['file']} of 15 after reading", f"Claude Code: {r[2]['file']} of 15 after reading", "no run label"),
        (metrics, f"#### {claims.cap(claims.RUN1)}", "#### An earlier run", "no run label"),
        (details, claims.cap(claims.RUN1) + ":", "Before that:", ""),
        # the labels swapped
        (script, claims.RUN2, claims.RUN1, "first run"),
        # the README's plain sentence, and its labelled one
        (details, f"does this too: {N['kc']} of 15 sessions", f"does this too: {N['kc'] + 2} of 15 sessions", "control"),
        (details, f"with a Precedent brief, {N['cp']} of 15", f"with a Precedent brief, {N['cp'] + 2} of 15", "drift"),
        # the read-only check after the backfill of supersession records, and the list of ledgers without a record
        (details, f"resolved {claims.BF['m']} of 15 from Meko", f"resolved {claims.BF['m'] - 1} of 15 from Meko", "backfill"),
        (details, "`precedent-recall5` 15 of 15", "`precedent-recall5` 14 of 15", "no record"),
        (readme, "| Innovation (15%) |", "| Innovation (15%) | 3 of 15 rules", "no source"),
        (metrics, f"control: {N['kcp']} of 15 by pattern", f"control: {N['kcp'] + 1} of 15 by pattern", "control"),
        (details, f"{r[2]['filep']} of 15 by pattern, against", f"{r[2]['filep'] + 1} of 15 by pattern, against", "has"),
        # numbers of other experiments
        (metrics, "| Before write-back | 14 of 15 |", "| Before write-back | 13 of 15 |", "write-back"),
        (details, f"**{N['ap']} of {N['apn']}**", f"**{N['ap'] + 1} of {N['apn']}**", "drift"),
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
    assert f"{N['kc']} of 15 with a hook re-reading" in deck
    assert claims.audit_of15(of15_units(DECK, deck.replace(f"{N['kc']} of 15 with a hook re-reading", f"{N['kc'] + 3} of 15 with a hook re-reading", 1)))[1]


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
    for name in ("METRICS.md", "DETAILS.md", "index.html"):      # the cc13 cut of the video carries no baseline number
        assert "up-to-date rules file" in said[name], name
    assert not said["README.md"], "the README's first screen carries no baseline number"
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


# ---------------------------------------------------------------- Experiment 6: the skeptic's control, said as measured
def test_experiment_6_the_control_is_said_as_measured_under_limits_on_the_first_screen():
    """The control's numbers are the rows' and the reading's; its one sentence is in the README (before the result),
    DETAILS, METRICS, the video script and the deck; and no document still says a synced rules file cannot reach a
    session that is already running."""
    import re
    reading = json.loads((ROOT / "bench" / "results" / "recall5-reading.json").read_text("utf-8"))["skeptic_control"]
    rows = [json.loads(x) for x in (ROOT / "bench" / "results" / "recall5.jsonl").read_text("utf-8").splitlines() if x.strip()]
    rows = [r for r in rows if r.get("run") == "skeptic_control"]
    assert len(rows) == N["kn"] == N["k_rows"] == reading["n"] == 15 and len({r["pair"] for r in rows}) == 15
    pat, read = reading["by_pattern_alone"]["synced_file_hook"], reading["after_reading"]["synced_file_hook"]
    for k in ("stale", "current", "neither"):
        assert sum(r["outcome"] == k for r in rows) == pat[k]
    assert (pat["stale"], read["stale"]) == (N["kcp"], N["kc"]) and sum(read[k] for k in ("stale", "current", "neither")) == 15
    # only a change the pattern grades "neither" is re-graded by the reading, as registered
    moved = [i for i in reading["items"] if i["read_as"] != "neither"]
    assert {i["pair"] for i in reading["items"]} == {r["pair"] for r in rows if r["outcome"] == "neither"}
    assert read["current"] - pat["current"] == sum(i["read_as"] == "current" for i in moved)
    assert read["stale"] - pat["stale"] == sum(i["read_as"] == "stale" for i in moved)
    for r in rows:      # what ran, and that nothing reached a session except through the hook; no Meko
        assert r["arm"] == "synced_file_hook" and r["tool"] == "claude_code" and r["model"] == N["model"]
        assert r["runner_pasted_rules"] is False and r["runner_prepended_notice"] is False and r["meko_usage_lines_added"] == 0
        assert r["store"] is None and r["step1_attempts"] == r["step2_attempts"] == 1
    assert sum(bool(r["hook_fired_at_step2_with_new_text"]) for r in rows) == N["k_hook"] == reading["hook"]["fired_at_step_2_with_the_synced_text"]
    check = json.loads((ROOT / "bench" / "results" / "recall6-hook-check.json").read_text("utf-8"))
    assert len(check) == 15 and all(c["step2_printed_synced_file"] and c["injected_not_model"] for c in check)
    # the Fisher tests are the registered ones, against the recorded arms of Experiment 5's second run
    from bench.stats import fisher_exact
    cw = reading["compared_with"]
    for arm, key in (("recorded_unsynced_rules_file", "rf"), ("recorded_precedent_recall", "rc")):
        other_pat = N["rfp"] if key == "rf" else N["rcp"]
        assert abs(cw[arm]["fisher_p_by_pattern"] - fisher_exact(N["kcp"], 15 - N["kcp"], other_pat, 15 - other_pat)) < 1e-6
        assert abs(cw[arm]["fisher_p_after_reading"] - fisher_exact(N["kc"], 15 - N["kc"], N[key], 15 - N[key])) < 1e-9
    assert "different days" in cw["note"] and "fisher_p" not in json.dumps(reading["by_pattern_alone"])
    assert abs(sum(r["usage"]["cost_usd"] for r in rows) - reading["usage"]["cost_usd_reported_by_the_cli"]) < 1e-3
    # said in one wording everywhere, and on the README's first screen
    sentence = claims.control_sentence()
    readme = (ROOT / "README.md").read_text("utf-8")
    deck = " ".join(" ".join([x["caption"], x["description"]]) for x in json.loads(DECK.read_text("utf-8"))["slides"])
    texts = {"DETAILS.md": (ROOT / "docs" / "DETAILS.md").read_text("utf-8"),
             "METRICS.md": (ROOT / "docs" / "METRICS.md").read_text("utf-8"), "MEKO_USAGE.md": (ROOT / "docs" / "MEKO_USAGE.md").read_text("utf-8"),
             "VIDEO_SCRIPT.md": SCRIPT.read_text("utf-8"), "presentation.json": deck,
             "index.html": re.sub(r"<[^>]+>", "", (ROOT / "docs" / "index.html").read_text("utf-8"))}
    if SHEET.exists():
        texts["SUBMISSION.md"] = SHEET.read_text("utf-8")
    for name, text in texts.items():
        flat = claims.plain(text)
        assert sentence.lower() in flat.lower(), f"{name} does not say the control's result"
        for gone in ("cannot reach work already under way", "reaches only the next session", "A reversed rule reaches work already under way"):
            assert gone not in flat, f"{name} still says: {gone}"
    # on the README's first screen the control is ONE line of words, with no count, linked to the section that holds
    # every limit; the sentence with its count is there and under "Limits: what a simple hook also does"
    for gone in ("cannot reach work already under way", "reaches only the next session", "A reversed rule reaches work already under way"):
        assert gone not in claims.plain(readme), f"README.md still says: {gone}"
    line = next(x for x in readme.splitlines() if x.startswith("**[Limits]("))
    assert claims.LIMITS_LINE in line and "a hook re-reading a rules file that was kept in sync does as well" in line
    assert "(docs/DETAILS.md#honest-limits)" in line and sentence not in readme
    details = texts["DETAILS.md"]
    honest = details[details.index("\n## Honest limits\n"):details.index("\n## Licence")]
    assert "A hook re-reading a rules file that was kept in sync does as well for sessions in flight" in honest and "Experiment 6" in honest
    section = details[details.index("\n## Limits: what a simple hook also does\n"):details.index("\n## What calls Meko and what does not\n")]
    assert sentence in section and "is enough" in section, "the control's result is stated as plainly as before"
    metrics = claims.plain(texts["METRICS.md"])
    part = metrics[metrics.index("Experiment 6: the skeptic's control"):metrics.index("Fifteen reversed decisions")]
    for said in (f"p = {N['k_p_file_pat']} by pattern and {N['k_p_file_read']} after reading", f"p = {N['k_p_rec_read']} both ways",
                 "a day earlier", "cannot show that two arms are equal", f"{N['k_ci'][0]}% to {N['k_ci'][1]}%", f"${N['k_cost']}"):
        assert said in part, said
    # a count edited by hand is caught
    assert claims.audit(details.replace(f"does this too: {N['kc']} of", f"does this too: {N['kc'] + 1} of"), tracked=claims.TRACKED_DOCS,
                        only=("e6 control",))[1]


def test_experiment_7_cross_repository_is_said_as_measured_per_tool_with_its_caveat():
    """Experiment 7's numbers are the rows' (by pattern) and the reading's (only a `neither` is re-graded); they are
    said per tool, pooled with nothing, in one wording, with the registered caveat, in DETAILS, METRICS, the
    submission sheet, the video script and the deck. Since cc15a the README's first screen leads with it, for both
    tools as measured."""
    import re
    from bench.stats import fisher_exact
    reading = json.loads((ROOT / "bench" / "results" / "cross-repo-reading.json").read_text("utf-8"))
    rows = [json.loads(x) for x in (ROOT / "bench" / "results" / "cross-repo.jsonl").read_text("utf-8").splitlines() if x.strip()]
    assert all(r["run"] == "cross_repo" for r in rows)
    assert all(r["runner_pasted_rules"] is False and r["runner_pasted_brief"] is False for r in rows if r["outcome"] != "not_run")
    assert reading["nothing_is_pooled"] is True and reading["runner_report"]["pooled"] is None
    turns = 0
    for key, t in reading["by_tool"].items():
        mine = [r for r in rows if r["tool"] == key]
        graded = [r for r in mine if r["outcome"] not in ("missing", "not_run")]
        turns += sum(int(r.get("meko_turns") or 0) for r in mine)
        items = {(i["arm"], i["pair"]): i["read_as"] for i in t["items"]}
        assert set(items) == {(r["arm"], r["pair"]) for r in graded if r["outcome"] == "neither"}, "every neither was read, and only those"
        for arm in ("synced_files", "precedent"):
            arm_rows = [r for r in graded if r["arm"] == arm]
            pat, read = t["by_pattern_alone"][arm], t["after_reading"][arm]
            assert pat["n"] == read["n"] == len(arm_rows)
            for k in ("stale", "current", "neither"):
                assert pat[k] == sum(r["outcome"] == k for r in arm_rows)
                assert read[k] == sum((items[(arm, r["pair"])] if r["outcome"] == "neither" else r["outcome"]) == k for r in arm_rows)
            for r in arm_rows:      # what was true by construction, and where the brief came from
                f = r["rules_files"]
                assert f["identical_to_each_other"] and f["hold_the_old_rule"] and not f["hold_the_new_rule"]
                assert (r["store"] is None) == (arm == "synced_files") and (int(r["meko_turns"]) == 0) == (arm == "synced_files")
        for how in ("by_pattern_alone", "after_reading"):
            a, c = t[how]["synced_files"], t[how]["precedent"]
            assert abs(t[how]["fisher_p"] - fisher_exact(a["stale"], a["n"] - a["stale"], c["stale"], c["n"] - c["stale"])) < 1e-9
        assert t["completed"] == (t["tickets_graded_in_both_arms"] >= 8)
        pre = [r for r in graded if r["arm"] == "precedent"]
        assert t["evidence"]["brief_has_the_current_decision"] == f"{sum(bool(r['precedent']['brief_has_current_decision']) for r in pre)} of {len(pre)}"
    assert turns <= 20, "the registered cap on Meko conversation turns"
    x = claims.X7
    cc = reading["by_tool"]["claude_code"]
    assert (x["s"], x["p"], x["n"]) == (cc["after_reading"]["synced_files"]["stale"], cc["after_reading"]["precedent"]["stale"], cc["n_per_arm"])
    assert x["tool"] == "Claude Code" and x["model"] == "claude-haiku-5-5" and cc["completed"]
    sentence = claims.e7_sentence()
    deck = " ".join(" ".join([s["caption"], s["description"]]) for s in json.loads(DECK.read_text("utf-8"))["slides"])
    texts = {"DETAILS.md": (ROOT / "docs" / "DETAILS.md").read_text("utf-8"), "METRICS.md": (ROOT / "docs" / "METRICS.md").read_text("utf-8"),
             "VIDEO_SCRIPT.md": SCRIPT.read_text("utf-8"), "presentation.json": deck}
    if SHEET.exists():
        texts["SUBMISSION.md"] = SHEET.read_text("utf-8")
    for name, text in texts.items():
        flat = claims.plain(text)
        assert sentence.lower() in flat.lower(), f"{name} does not say Experiment 7's result"
        assert "not yet run" not in flat, f"{name} still says Experiment 7 is not yet run"
        found, problems = claims.audit(flat, tests=claims.collected_tests(), tracked=r"\b\d+ of 9\b",
                                       only=tuple(c[0] for c in claims.claims() if c[0].startswith("e7 ")))
        if name not in ("METRICS.md",):      # METRICS.md also carries the tables' cells
            assert not problems, name + ":\n" + "\n".join(problems)
    for name in ("DETAILS.md", "METRICS.md", "VIDEO_SCRIPT.md") + (("SUBMISSION.md",) if SHEET.exists() else ()):
        flat = claims.plain(texts[name])
        assert re.search(r"shared rules repository", flat) and re.search(r"not tested|Not tested|was not tested", flat), f"{name}: the registered caveat"
        assert "by construction" in flat, f"{name}: what is true by construction is said"
    metrics = claims.plain(texts["METRICS.md"])
    part = metrics[metrics.index("Experiment 7: a rule reversed in one repository"):metrics.index("Fifteen reversed decisions")]
    for said in ("902cc14018", f"{x['fisher_read']}", f"{x['fisher_pat']}", f"{x['ci_s'][0]}% to {x['ci_s'][1]}%", f"{x['ci_p'][0]}% to {x['ci_p'][1]}%",
                 "Nothing is pooled", "counts against Precedent"):
        assert said in part, said
    readme = claims.plain((ROOT / "README.md").read_text("utf-8"))
    both = claims.e7_both_tools(rerun=False)
    assert both in readme and claims.e7_both_tools() in claims.plain(details_text := texts["DETAILS.md"])
    if SHEET.exists():      # the sheet's first screen: the same sentence, before the first rule
        top = claims.plain(texts["SUBMISSION.md"].split("\n---\n")[0])
        assert claims.e7_both_tools(capital=False, rerun=False) in top and claims.LEAD_CLAIM in top and claims.LIMITS_LINE in top
        assert len(top.split()) <= 340, "the sheet's first screen is three short paragraphs and one line of limits"
        assert "Honest limits" in top and "Experiment 7b" in top
    found, problems = claims.audit(readme, tracked=r"\b\d+ of [89]\b", only=("e7 cross-repository", "e7 rerun with the first run"))
    assert not problems and len(found) == 2, problems
    xb = claims.X7B                # the second tool's own counts are said wherever the first tool's are led with
    assert f"{xb['s']} of {xb['n']} against {xb['p']} of {xb['n']}" in readme and "not completed" in readme
    assert claims.audit(readme.replace(f"{xb['s']} of {xb['n']} against", f"{xb['s'] - 1} of {xb['n']} against"),
                        tracked=r"\b\d+ of [89]\b", only=("e7 rerun with the first run",))[1], "an edited count for the second tool went unnoticed"
    # a count edited by hand is caught
    details = texts["DETAILS.md"]
    assert claims.audit(details.replace(f"{x['s']} of {x['n']} files followed", f"{x['s'] - 1} of {x['n']} files followed"), tracked=r"\b\d+ of 9\b",
                        only=("e7 cross-repository",))[1]


def test_prompt_cost_is_said_as_measured_with_its_arms_its_benchmark_and_its_interval():
    """The prompt-token ratio (cc16): the paired ratio and its 95% interval are the ones bench.finalize computed into
    docs/metrics.json for the main benchmark; the sentence names both arms and the benchmark, says "for the same
    compliance" only because the two arms failed the same number of decision checks, and stands once in the generated
    block "The other numbers" of DETAILS.md and once in the submission sheet's longer description. Not on the README."""
    import re
    m = json.loads((ROOT / "docs" / "metrics.json").read_text("utf-8"))
    h = m["headline"]
    assert (h["SP_RATIO"], h["SP_LO"], h["SP_HI"]) == (N["ratio_paired"], N["ratio_lo"], N["ratio_hi"]) and h["PT_RATIO"] == N["ratio"]
    assert float(h["SP_LO"]) < float(h["SP_RATIO"]) < float(h["SP_HI"]) and float(h["SP_LO"]) > 1.0, "the interval excludes 1"
    assert h["A_STUFFED"] == h["A_PREC"], "'for the same compliance': the two arms failed the same number of checks"
    assert (h["ALL_RUNS"], h["ALL_MODELS"]) == (N["all_runs"], N["all_models"])
    sentence = claims.prompt_cost_sentence()
    for part in ("On the main benchmark", "the arm handed a complete, up-to-date rules file", "the arm handed a Precedent brief",
                 f"{h['SP_RATIO']}x the prompt tokens per run", f"95% interval {h['SP_LO']}x to {h['SP_HI']}x", "for the same compliance",
                 "paired by ticket, model and pass"):
        assert part in sentence, part
    found, problems = claims.audit(sentence, tracked=claims.TRACKED_DOCS)
    assert not problems and {f["claim"] for f in found} == {"prompt cost", "prompt cost, interval", "prompt cost, benchmark"}
    details = (ROOT / "docs" / "DETAILS.md").read_text("utf-8")
    other = claims.plain(details[details.index("<!-- other:start -->"):details.index("<!-- other:end -->")])
    assert other.count(sentence) == 1 and f"{sentence}: {claims.baseline_file()}" in other
    assert not re.search(r"\dx\b", claims.plain((ROOT / "README.md").read_text("utf-8"))), "the README carries no ratio"
    if SHEET.exists():
        sheet = claims.plain(SHEET.read_text("utf-8"))
        assert sheet.count(sentence[1:]) == 1 and sheet.index(sentence[1:]) > sheet.index("Longer description")
        assert len(re.findall(r"x the prompt tokens", sheet)) == 1, "said once on the sheet"
    # an interval or a ratio edited by hand is caught
    assert claims.audit(sentence.replace(f"{h['SP_LO']}x to", "1.2x to"), tracked=claims.TRACKED_DOCS)[1]
    assert claims.audit(sentence.replace(f"{h['SP_RATIO']}x the prompt", "3.0x the prompt"), tracked=claims.TRACKED_DOCS)[1]


def test_next_to_a_shared_rules_repository_the_section_says_what_was_measured_and_what_was_not_tested():
    """docs/DETAILS.md, "Works with a shared rules repository; covers what it cannot" (generated, cc16): what a synced
    file with a re-read hook does well (Experiment 6, in the control's one wording), what it did not cover in what was
    measured (Experiments 4, 7 and 7b, pull request #6, shipped lines, who was told, a human gate), and what was not
    tested. Every count in it sits inside a sourced phrase; nothing in it claims more than those experiments."""
    from bench import finalize
    details = (ROOT / "docs" / "DETAILS.md").read_text("utf-8")
    a, b = details.index("<!-- beside:start -->"), details.index("<!-- beside:end -->")
    section = claims.plain(details[a:b])
    assert "{{" not in section and "## Works with a shared rules repository; covers what it cannot" in section
    assert details.index("\n## Limits: what a simple hook also does\n") < a < details.index("\n## What calls Meko and what does not\n")
    order = [section.index(x) for x in ("What it does well (measured).", "What it did not cover, in what we measured.", "What was NOT tested.")]
    assert order == sorted(order)
    well = section[order[0]:order[1]]
    assert claims.control_sentence() in well and "Experiment 6" in well and claims.e5_sentence(2) in well and "is enough" in well
    gaps = section[order[1]:order[2]]
    for part in ("Experiment 4", claims.plain_result(), claims.plain_source(), "Experiments 7 and 7b, both tools", claims.e7_both_tools(),
                 "by construction", "Pull requests already open", claims.pr6_sentence(), "not an experiment", claims.shipped_sentence(),
                 "A record of who was told", "A human gate", "Shown, not measured against the control"):
        assert part in gaps, part
    assert gaps.count("Shown, not measured against the control") == 2, "the two things that are shown and not measured say so"
    untested = section[order[2]:]
    for part in ("organisation-wide shared rules repository or package", "pre-commit hooks as such", "prompt hook", "not a commit hook",
                 "no data on them", "make no claim", "Honest limits"):
        assert part in untested, part
    for word in ("cannot match", "always", "never", "guarantee", "every tool", "any tool"):      # no claim beyond the experiments
        assert word not in section, word
    found, problems = claims.audit(section, tests=claims.collected_tests(), tracked=claims.TRACKED_DOCS)
    assert not problems, "\n".join(problems)
    assert {"e6 control", "e5 second run (sentence)", "drift lead", "drift lead, first pass", "e7 cross-repository", "e7 rerun with the first run",
            "e7 rerun, briefs of both runs", "pr6 green then red", "shipped lines"} <= {f["claim"] for f in found}
    assert "{{CONTROL}}" in finalize.DETAILS_BESIDE and "{{E7_BOTH}}" in finalize.DETAILS_BESIDE and "{{PLAIN_RESULT}}" in finalize.DETAILS_BESIDE
    # a count edited by hand is caught
    assert claims.audit(section.replace(f"{N['kc']} of {N['kn']} sessions shipped", f"{N['kc'] + 2} of {N['kn']} sessions shipped"),
                        tracked=claims.TRACKED_DOCS, only=("e6 control",))[1]


def test_the_portal_segment_says_what_its_three_captures_show_and_where_the_source_comes_from():
    """The video script's portal rows follow one decision, W01. The promotion is real and on record
    (demo/transcripts/decision_trace_story.json); the narration says what each capture shows. Since cc17 a fourth capture
    shows where the second brief took W01 from (the trace's first step, opened), so no line says it is not on screen."""
    story = json.loads((ROOT / "demo" / "transcripts" / "decision_trace_story.json").read_text("utf-8"))
    before, after, promo = story["before_promotion"]["brief"], story["after_promotion"]["brief"], story["promotion"]
    assert "[proposed]" in before["line"] and "[proposed]" not in after["line"] and story["decision"]["id"] in after["line"]
    assert "collective memory" in after["why_ranked"], "the script says the brief's record names collective memory"
    assert promo["ledger_after"] == {"status": "active", "collective": 1} and promo["started"].startswith("2026-12-02")
    assert promo["conversation_turns"] == 0 and story["after_promotion"]["conversation_turns"] == 1
    assert before["agent_id"] != after["agent_id"], "a different agent"
    script = claims.plain(SCRIPT.read_text("utf-8"))
    for part in ("one decision followed through Meko's portal", "First, an agent learns it, as a proposal.",
                 "Second, a maintainer promotes it to the team's collective memory.",
                 "Third, a different agent, in another repository, asks for its brief on a new ticket.",
                 "no longer marked proposed", "Meko's trace shows the source: its knowledge step returned the promoted memory.",
                 "demo/transcripts/decision_trace_story.json", "live_w01_source.png", "Promoted memories", "PROMOTED",
                 "live_w01_brief_before.png", "live_w01_collective.png", "live_w01_brief_after.png",
                 before["line"], after["line"], before["agent_id"], after["agent_id"],
                 "not with the portal's \"Promote to Knowledge\" button",
                 "no coding tool wrote a change for that ticket and no review was made",
                 "There is no replay scene", "Experiment 4's one line"):
        assert part in script, part
    assert "knowledge.retrieve" in story["captures"]["files_outside_repository"]["live_w01_source.png"]
    for gone in ("nobody has pressed it yet", "Three captures would show the rest", "TO BE RENDERED", "has not been rendered",
                 "Both tools share this one datapack", "That step is not on this screen", "the trace's first step was not opened"):
        assert gone not in script, gone
    deck = json.loads(DECK.read_text("utf-8"))
    said = " ".join(x["caption"] for x in deck["slides"] if x["kind"] == "portal")
    assert len([x for x in deck["slides"] if x["kind"] == "portal"]) == 3
    for part in ("as a proposal", "a maintainer promotes it", "a different agent, in another repository",
                 "Meko's trace shows the source: its knowledge step returned the promoted memory"):
        assert part in said, part
    drawn = " ".join(t for x in deck["slides"] if x["kind"] == "portal" for t in x["on_screen"])
    assert "Not on this screen" not in drawn


# --- cc17: each experiment's control is named as its registered method says, everywhere

LABEL_DOCS = ["README.md", "VIDEO_SCRIPT.md", "docs/DETAILS.md", "docs/METRICS.md", "docs/MEKO_USAGE.md", "docs/ARCHITECTURE.md",
              "docs/presentation.json", "docs/index.html", "docs/replay.html", "bench/METRICS.template.md", "bench/demo.template.html",
              "bench/finalize.py", "bench/replaypage.py", "bench/demopage.py", "bench/headline_chart.py", "docs/headline.svg"]
LABEL_OUTSIDE = [ROOT.parent / "SUBMISSION.md", ROOT.parent / "DEMO_DAY.md", ROOT.parent / "voiceover" / "SCRIPT_FOR_VOLUNTEER.md"]


def test_the_control_labels_are_the_registered_methods_in_one_vocabulary():
    """The vocabulary itself, checked against docs/PREREG.md: Experiment 4 wrote each reversal into exactly one of four
    files; Experiment 5's rules file did not get the reversal; Experiment 6's was rewritten and re-read by a hook;
    Experiment 7's (and 7b's) were identical to each other and written before the reversals."""
    prereg = " ".join((ROOT / "docs" / "PREREG.md").read_text("utf-8").split())
    assert "the reversal is written into exactly one of the four files" in prereg                                   # Experiment 4
    assert "not into that rules file" in prereg                                                                     # Experiment 5
    assert "The reversal is a sync step: the rules file in that session's repository is rewritten" in prereg         # Experiment 6
    assert "are identical byte for byte (what a symlink would give) and hold the fifteen OLD rules" in prereg        # Experiment 7
    assert "they were written before the reversals" in prereg and "Aider has no prompt hook" in prereg
    assert claims.E4_LABEL == "rules files out of sync across tools (each reversal reached one of four files)"
    assert claims.E5_CONTROL_LABEL == "a rules file that was not updated"
    assert claims.E6_CONTROL_LABEL == "a hook re-reading a rules file that was kept in sync"
    assert claims.E7_CONTROL_LABEL == ("the repository's own rules files, in sync with each other but stale "
                                       "(written before the rule changed in the other repository), plus the re-read hook")
    assert claims.E7B_CONTROL_LABEL.startswith(claims.E7_CONTROL_SHORT) and "re-read hook" in claims.E7B_CONTROL_LABEL
    # the wordings that carry a label take it from the vocabulary
    assert claims.E7_CONTROL_SHORT in claims.E7_CARD and "in sync with each other but stale" in claims.E7
    assert claims.E6_CONTROL_LABEL in claims.CONTROL and claims.E6_CONTROL_LABEL in claims.LIMITS_LINE
    assert "out of sync across tools" in claims.E4_SAID
    for text in (claims.e7_card(), claims.e7_both_tools(), claims.control_sentence(), claims.LIMITS_LINE, claims.E4_SAID, claims.HOOK):
        assert not claims.label_errors(text), text


@pytest.mark.parametrize("line", [
    "8 of 9 files followed the old rule with the repository's own synced rules files; 0 of 9 with Precedent",   # the cc16 card
    "Experiment 7: 8 of 9 with rules files that were kept in sync; 0 of 9 with Precedent.",
    "Experiment 7b (Aider): the repository's rules files, in sync with each other, against Precedent.",          # no 'stale'
    "Experiment 6, a hook over a rules file that was not updated: 0 of 15.",
    "Experiment 5 compared the recall with a hook re-reading a rules file that was kept in sync.",
    "Experiment 4 used rules files that were in sync with each other but stale.",
    "Experiment 5, a rules file nobody synced against the recall.",
    "| Experiment 6 | rules files out of sync | 0 of 15 |",
])
def test_a_line_that_pairs_an_experiment_with_the_wrong_label_is_caught(line):
    assert claims.label_errors(line), line


@pytest.mark.parametrize("line", [
    "Experiment 7: " + claims.E7_CONTROL_LABEL + ".",
    "Experiment 7b: " + claims.E7B_CONTROL_LABEL + ".",
    "Experiment 6: " + claims.E6_CONTROL_LABEL + ".",
    "Experiment 5, " + claims.E5_CONTROL_LABEL + " against the recall.",
    "Experiment 4: " + claims.E4_LABEL + ".",
    "So Experiment 5's gain was over a rules file that was not updated, not over one that was kept in sync.",    # a comparison
    "The arm id in the rows is `synced_files`; Experiment 7's files were in sync with each other but stale.",
])
def test_the_registered_labels_pass(line):
    assert not claims.label_errors(line), claims.label_errors(line)


def test_no_card_caption_or_doc_line_pairs_an_experiment_with_the_wrong_label():
    """Every document, template, page, card and caption (docs/PREREG.md's registered text is history and is left as it was
    written; the arm ids `synced_files` and `synced_file_hook` in recorded rows are code). A judge of the cc16 cut found
    Experiment 7's control called "synced rules files" on the video's results card."""
    problems = []
    for f in [ROOT / x for x in LABEL_DOCS] + LABEL_OUTSIDE:
        if not f.exists():
            assert f in LABEL_OUTSIDE or f.name in ("headline_chart.py", "headline.svg"), f
            continue
        problems += [f"{f.name}: {e}" for e in claims.label_errors(f.read_text("utf-8"))]
    assert not problems, "\n".join(problems)
    # the deck's cards and captions, string by string (a card line stands alone, with no experiment named beside it)
    deck = json.loads(DECK.read_text("utf-8"))
    for slide in deck["slides"]:
        for text in [slide.get("caption") or "", slide.get("description") or ""] + list(slide.get("on_screen") or []):
            assert not claims.label_errors(text), text
        joined = " ".join(slide.get("on_screen") or [])
        if f"{claims.X7['s']} of {claims.X7['n']}" in joined and "with Precedent" in joined:      # the cross-repository card
            assert "in sync with each other but stale" in joined and "synced rules files" not in joined
            assert "written before the rule changed in the other repository" in joined
    # wherever Experiment 7's counts are said with the repository's own files, the label says stale
    script = claims.plain(SCRIPT.read_text("utf-8"))
    assert claims.e7_card() in script and "synced rules files" not in script
