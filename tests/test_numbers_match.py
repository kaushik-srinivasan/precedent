"""Numbers said in the video script, the deck, the README and the submission sheet equal the result files.

Every number-bearing phrase must match a claim in bench/claims.py, whose values are read from
bench/results/*.json(l) and docs/metrics.json (the test count from `pytest --collect-only -q`).
A number edited by hand fails here: either its phrase now carries the wrong value, or the
phrase no longer matches and the number stands without a source.
"""
import json
import re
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
    assert len(claims.second_family_rows()) == 2 * N["bn"] == N["b_rows"], "recall5.jsonl against recall5-reading.json"
    assert (h["DRB_STALE"], h["DRB_N"], h["DRB_PREC"], h["DRB_PREC_N"]) == (N["c"], N["cn"], N["cp"], N["cpn"])
    drift = [json.loads(x) for x in (ROOT / "bench" / "results" / "drift.jsonl").read_text("utf-8").splitlines() if x.strip()]
    assert len(drift) == N["cruns"], "drift.jsonl against drift-reading.json"
    assert (h["OSS_PULL"], h["OSS_DAYS"], h["OSS_N"], h["OSS_FROZEN"]) == (N["pr"], N["days"], N["found"], N["frozen"])
    assert N["verdict"] == "block" and h["OSS_VERDICT"] == "blocked"
    assert h["A_STUFFED"] == h["A_PREC"], "'in both arms' is said of the baseline: the two arms must be equal"


def test_video_script_numbers():
    check(SCRIPT.read_text("utf-8"), claims.TRACKED_ALL,
          ["drift lead", "drift lead, runs", "e7 cross-repository", "e7 cross-repository (card)", "pr6 green then red",
           # Experiment 7b is the headline (2026-12-06), always with its first run beside it
           "e7 rerun with the first run", "e7 rerun card, first run", "e7 first run, p", "e7 rerun, detail", "e7 second family",
           # cc25: the receipts card, its two panels of the same size, and the first run in its locked wording
           "e7 cc25 receipts, 7b panel", "e6b cc25 receipts panel", "e7 cc25 first run", "e7 cc25 first run, with p",
           "e7 rerun, script source", "e6b script source"])


def test_deck_numbers():
    deck = json.loads(DECK.read_text("utf-8"))
    seen = set()
    for s in deck["slides"]:
        text = " ".join([s["caption"], s["description"], *s["on_screen"]])
        found = check(text, claims.TRACKED_ALL, [])
        assert s["numbers"] == found, f"slide {s['slide']}: the listed numbers are not the ones in its text"
        seen |= {f["claim"] for f in found}
    # cc25: ONE card carries the results (the receipts): Experiment 7b and Experiment 6b in two panels of the same size, the
    # first run in its locked wording, said and drawn; the closing card repeats no number and ends on re-checking the pull
    # requests already open
    assert {"e7 cc25 receipts, 7b panel", "e6b cc25 receipts panel", "e7 cc25 first run", "e7 cc25 first run, with p",
            "e7 rerun caption", "e6b deck card (spoken)", "e7 cc25 meko resolution", "pr6 green then red"} <= seen
    receipts = [s for s in deck["slides"] if {"e7 cc25 receipts, 7b panel", "e6b cc25 receipts panel"} <= {f["claim"] for f in s["numbers"]}]
    assert len(receipts) == 1, "one receipts card, with both panels"
    closing = deck["slides"][-1]
    assert not {f["claim"] for f in closing["numbers"]}, "the closing card repeats no number"
    assert "re-checks the pull requests already open" in " ".join(closing["on_screen"]) + closing["caption"]
    assert "tests" not in deck, "the deck carries no suite size: adding a test must not force a rebuild"
    # one deck: the pitch pages, then one page per scene; the PDF has exactly those pages
    assert deck["pages"] == len(deck["pitch"]) + len(deck["slides"]) and len(deck["slides"]) == claims.DECK_SCENES
    for page in deck["pitch"]:
        found = check(" ".join([page["title"], *page["bullets"], page["footer"], page["visual"]]), claims.TRACKED_ALL, [])
        assert page["numbers"] == found, f"pitch page {page['page']}: the listed numbers are not the ones in its text"
    pdf = (ROOT / "docs" / "presentation.pdf").read_bytes()
    assert len(re.findall(rb"/Type\s*/Page(?!s)", pdf)) == deck["pages"], "the PDF's page count is the deck's"


def test_readme_numbers():
    """The README's first screen (cc24) says ONE number, Experiment 7b with its first run, and Experiment 6b's file
    updated at once in the same sentence; then, in the judges' box, one number per criterion. Every other number is in
    docs/DETAILS.md, in the generated block "The other numbers", from the same source."""
    readme = (ROOT / "README.md").read_text("utf-8")
    want = {"e8 front number", "e8 judges hits", "backstage pull request",
            "backstage pull request link", "self-learning replay", "judges pr6", "judges deck",
            "e7 cc25 first run"}      # cc25: the first run's locked wording is also a claim of its own (the receipts card says it)
    check(readme, claims.TRACKED_DOCS, want)
    found, _ = claims.audit(readme, tests=claims.collected_tests(), tracked=claims.TRACKED_DOCS)
    assert {f["claim"] for f in found} == want, sorted({f["claim"] for f in found})
    details = (ROOT / "docs" / "DETAILS.md").read_text("utf-8")
    other = details[details.index("<!-- other:start -->"):details.index("<!-- other:end -->")]
    check(other, claims.TRACKED_DOCS,
          ["e7 second family", "e7 rerun, detail", "drift lead", "drift lead, runs",
           "backstage pull request", "backstage days", "backstage frozen rules file",
           "backstage new lines", "up-to-date file baseline", "e5b replication", "pr6 green then red",
           "prompt cost", "prompt cost, interval", "prompt cost, benchmark", "e8a result"])


def test_submission_sheet_numbers():
    if not SHEET.exists():
        pytest.skip("SUBMISSION.md is kept outside the repository")
    check(SHEET.read_text("utf-8"), claims.TRACKED_DOCS,
          ["e7 cross-repository", "e7 second family", "e7 rerun with the first run", "e7 rerun, detail", "drift lead",
           "e5b replication", "pr6 green then red", "backstage pull request",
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
    """The lead of the guided demo page (docs/index.html): the claim, Experiment 7b as measured with its first run,
    what is on record and one line of limits with the known limit; under it, smaller, the drift number, the baseline
    and Experiment 5b, called exploratory."""
    import re
    html = (ROOT / "docs" / "index.html").read_text("utf-8")
    lead = html[html.index('<p class="pitch">'):html.index("</p>", html.index('<p class="more small">'))]
    assert "{{" not in lead
    text = re.sub(r"<[^>]+>", "", lead)
    check(text, claims.TRACKED_ALL, ["e7 cross-repository", "e7 rerun with the first run", "e7 rerun, briefs of both runs", "drift lead",
                                     "drift lead, runs", "e5b replication", "up-to-date file baseline"])
    first = re.sub(r"<[^>]+>", "", html[html.index('<p class="pitch">'):html.index('<p class="more">')])
    assert claims.LEAD_CLAIM in first and claims.e7_both_tools() in first, "the page opens on the claim and Experiment 7b"
    assert [f["claim"] for f in claims.audit(first, tracked=claims.TRACKED_ALL)[0]] == ["e7 cross-repository", "e7 rerun with the first run", "e7 first run, p",
                                                                                     "e7 rerun, briefs of both runs"]
    assert "honest-limits" in lead and claims.LIMITS_LINE in text and claims.KNOWN_LIMIT in text
    order = [text.index(x) for x in (claims.LEAD_CLAIM, "Measured across repositories", "Its first run, not completed",
                                     "On record.", "pull request 6", "Limits:", claims.KNOWN_LIMIT, "The drift number.",
                                     "Exploratory, one tool.")]
    assert order == sorted(order), "claim, cross-repository result, what is on record, one line of limits, then the rest"
    template = (ROOT / "bench" / "demo.template.html").read_text("utf-8")
    for key in ("{{LEAD_CLAIM}}", "{{E7_BOTH}}", "{{LIMITS_LINE}}", "{{PLAIN_RESULT}}", "{{KNOWN_LIMIT}}"):
        assert key in template, key


def test_the_withdrawn_live_clip_is_gone_and_where_the_ledger_runs_is_said():
    """The two-tool live clip was withdrawn on 2026-12-06 with the tool integration it used: its transcript is not in
    the repository and no document sends a reader to it. Where the ledger runs is still said in both cases."""
    assert not (ROOT / "demo" / "transcripts" / "two_tools_live.json").exists()
    assert not (ROOT / "docs" / "two-tools-block.jpg").exists()
    for path in [ROOT / "README.md", ROOT / "docs" / "DETAILS.md", SCRIPT]:
        assert "two_tools_live" not in path.read_text("utf-8"), path.name
    for path in [ROOT / "docs" / "DETAILS.md"] + ([SHEET] if SHEET.exists() else []):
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
    readme = (ROOT / "README.md").read_text("utf-8")     # cc23: the judges' box keeps one number per criterion
    assert "Experiment 5b" not in readme
    assert claims.e5b_sentence() not in readme and "sessions per arm" not in readme, "Experiment 5b's counts are in DETAILS.md"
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
    # cc23: the README's judges' box links each criterion once; the PR #7 checks tab now lives in DETAILS and the recall pages
    for name in ("docs/DETAILS.md", "docs/recall.html", "bench/recall.template.html"):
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
    assert p6["url"] + ")" in readme and not re.search(claims.PR6_RX, claims.plain(readme)), \
        "the README links the pull request; the run, the checks tab and the two times are in DETAILS.md"
    assert claims.JUDGES_PR6.format(seconds=p6["seconds"]) in readme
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
    said7 = f"{x['s']} of {x['n']} files followed the old rule; with Precedent, {x['p']} of {x['n']}"
    said_front = f"shipped the old rule in {x['s']} of {x['n']} tickets, and with Precedent in {x['p']} of {x['n']}"   # cc24
    for form in (claims.e7_both_tools(), claims.e7_both_tools(rerun=False), claims.e7_detail(),
                 " ".join(claims.e7_rerun(c) for c in claims.E7_R_CARD)):
        assert (rerun in form or said7 in form) and first in form, "the two Aider results are quoted together"
    texts = {"README.md": (ROOT / "README.md").read_text("utf-8"), "DETAILS.md": (ROOT / "docs" / "DETAILS.md").read_text("utf-8"),
             "METRICS.md": (ROOT / "docs" / "METRICS.md").read_text("utf-8"), "MEKO_USAGE.md": (ROOT / "docs" / "MEKO_USAGE.md").read_text("utf-8"),
             "VIDEO_SCRIPT.md": SCRIPT.read_text("utf-8"), "index.html": (ROOT / "docs" / "index.html").read_text("utf-8")}
    if SHEET.exists():
        texts["SUBMISSION.md"] = SHEET.read_text("utf-8")
    for name, text in texts.items():
        flat = claims.plain(text)
        if rerun in flat or said7 in flat or said_front in flat:
            assert first in flat and "not completed" in flat, f"{name} quotes Experiment 7b without the first run's result"
        if name not in ("METRICS.md", "index.html"):      # METRICS.md also carries the tables' cells
            found, problems = claims.audit(flat, tracked=r"\b\d+ of 9\b", only=tuple(c[0] for c in claims.claims() if c[0].startswith(("e7 ", "e8"))))
            assert not problems, name + ":\n" + "\n".join(problems)
    for name in ("README.md", "DETAILS.md", "METRICS.md") + (("SUBMISSION.md",) if SHEET.exists() else ()):
        assert any(s in claims.plain(texts[name]) for s in (rerun, said7, said_front)), f"{name} does not say Experiment 7b's result"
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
    assert said_front in readme and claims.audit(readme.replace(said_front, said_front.replace(f"in {x['p']} of", "in 0 of")),
                                                 tracked=r"\b\d+ of [89]\b", only=("e8 front number",))[1], "an edited count for the rerun went unnoticed"
    first_said = f"Its first run (Experiment 7's Aider part, not completed): {o['s']} of {o['n']} against {o['p']} of {o['n']}"
    assert first_said in readme and claims.audit(readme.replace(first_said, first_said.replace(f"against {o['p']} of", "against 0 of")),
                                                 tracked=r"\b\d+ of [89]\b", only=("e8 front number",))[1], "an edited count for the first run went unnoticed"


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
                     (f"{claims.X7R['s']} of {claims.X7R['n']} files followed the old rule; with Precedent",
                      f"{claims.X7R['s'] - 1} of {claims.X7R['n']} files followed the old rule; with Precedent"),
                     (f"Its first run, not completed: {claims.X7B['s']} of {claims.X7B['n']} against {claims.X7B['p']} of {claims.X7B['n']}",
                      f"Its first run, not completed: {claims.X7B['s']} of {claims.X7B['n']} against 0 of {claims.X7B['n']}")):
        assert old in text, old
        assert claims.audit(text.replace(old, new), tests=n)[1], f"'{old}' -> '{new}' went unnoticed"
    other = details[details.index("<!-- other:start -->"):details.index("<!-- other:end -->")]
    for old, new in ((f"{N['days']} full days", f"{N['days'] + 1} full days"),
                     (f"#{N['pr']}", f"#{N['pr'] + 1}"),
                     (f"{N['stuffed']} of {N['applicable']} in both arms", f"{N['stuffed'] + 1} of {N['applicable']} in both arms")):
        assert old in other, old
        assert claims.audit(other.replace(old, new), tests=n, tracked=claims.TRACKED_DOCS)[1], f"'{old}' -> '{new}' went unnoticed"


# ---------------------------------------------------------------- every "N of 15", with the run it is from
OF15_FILES = ("docs/METRICS.md", "docs/DETAILS.md", "README.md", "VIDEO_SCRIPT.md")


def of15_units(path, text=None):
    """The units a number is read in: a table row, list item or paragraph of a document; a slide of the deck."""
    text = path.read_text("utf-8") if text is None else text
    if path.suffix == ".json":
        deck = json.loads(text)      # cc25: the pitch pages are read too, page by page
        return ([(None, " ".join([s["caption"], s["description"], *s["on_screen"]])) for s in deck["slides"]]
                + [(None, " ".join([p["title"], *p["bullets"], p["footer"], p["visual"]])) for p in deck.get("pitch", [])])
    return claims.md_units(text)


def of15_files():
    return [ROOT / f for f in OF15_FILES] + [DECK] + ([SHEET] if SHEET.exists() else [])


def test_every_n_of_15_is_sourced_and_no_withdrawn_run_is_said():
    """METRICS, DETAILS, README, SUBMISSION, VIDEO_SCRIPT, the deck: no "N of 15" stands outside a known phrase. Since
    the withdrawal of 2026-12-06 no Experiment 5 run, no Experiment 6 count and no drift pass of fifteen per arm is said:
    what remains of fifteen is the backfill check, the context-only count, write-back and the ledgers' record counts."""
    seen = {}
    for path in of15_files():
        found, problems = claims.audit_of15(of15_units(path))
        assert not problems, path.name + ":\n" + "\n".join(problems)
        seen[path.name] = {f["claim"] for f in found}
    for name in ("README.md", "VIDEO_SCRIPT.md", "presentation.json"):
        assert not seen[name], (name, sorted(seen[name]))
    for name in ("METRICS.md", "DETAILS.md"):
        flat = claims.plain((ROOT / "docs" / name).read_text("utf-8"))
        for gone in ("second run, notice delivered by", "first run, notice prepended by the runner", "does this too: 0 of 15"):
            assert gone not in flat, (name, gone)



def test_the_metrics_headline_carries_the_deviation_and_experiment_7b():
    """METRICS.md's headline opens on the lead box (cc24: Experiment 7b with its first run, Experiment 6b as prominent,
    8A beside it), links the deviation note, which is said word for word under its own title, and its headline table
    carries Experiment 7b with its first run and Experiment 4's pass B; the withdrawn experiments are stubs that say so."""
    metrics = (ROOT / "docs" / "METRICS.md").read_text("utf-8")
    head = metrics[:metrics.index("## The question")]
    assert claims.lead_box() in head and "(#deviations-from-the-registration)" in head and "Deviation from preregistration" not in head
    assert head.index(claims.lead_box()) < head.index("| | Without Precedent | With Precedent |"), "the lead comes first"
    dev = metrics[metrics.index("\n## Deviations from the registration\n"):]
    assert claims.DEVIATION in dev[:dev.index("\n## ", 5)] and claims.LEAD_REASON in dev[:dev.index("\n## ", 5)]
    flat = claims.plain(head)
    x, o = claims.X7R, claims.X7B
    assert f"{x['s']} of {x['n']}" in flat and f"{o['s']} of {o['n']}" in flat and "not completed" in flat
    assert f"{N['c']} of {N['cn']}" in flat and f"{N['cp']} of {N['cpn']}" in flat and "pass B" in flat
    template = (ROOT / "bench" / "METRICS.template.md").read_text("utf-8")
    assert "{{DEVIATION}}" in template and claims.DEVIATION not in template, "the note is filled in, not typed"
    assert template.index("{{LEAD_BOX}}") < template.index("## The question") < template.index("{{DEVIATION}}")
    assert "{{MEASURED_FROM}}" in template and "{{DATE}}" not in template, "the dates are the result files' own"
    from bench import finalize
    frm, to = finalize.measured_range()
    assert f"measured between {frm} and {to} (UTC" in metrics
    body = claims.plain(metrics)
    for heading in ("Experiment 5", "Experiment 6"):     # cc24: the first mention past the lead box and the table rows of 5b and 6b
        at = re.search(heading + r"(?![b\d])", body).start()
        assert "withdrawn" in body[at:][:2000].lower(), heading



def test_a_hand_edit_of_an_n_of_15_is_caught():
    metrics, readme = ROOT / "docs" / "METRICS.md", ROOT / "README.md"
    details = ROOT / "docs" / "DETAILS.md"
    edits = [
        # the read-only check after the backfill of supersession records, and the list of ledgers without a record
        (details, f"resolved {claims.BF['m']} of 15 from Meko", f"resolved {claims.BF['m'] - 1} of 15 from Meko", "backfill"),
        (details, "`precedent-recall5` 15 of 15", "`precedent-recall5` 14 of 15", "no record"),
        (readme, "| Innovation (15%) |", "| Innovation (15%) | 3 of 15 rules", "no source"),
        # numbers of other experiments
        (metrics, "| Before write-back | 14 of 15 |", "| Before write-back | 13 of 15 |", "write-back"),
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
    assert claims.audit_of15(of15_units(DECK, deck.replace("Every number and limit", "0 of 15 with a hook. Every number and limit", 1)))[1]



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
def test_experiment_6_is_withdrawn_and_the_known_limit_is_said_word_for_word():
    """Experiment 6 (the skeptic's control) was withdrawn on 2026-12-06 with the tool integration it ran on. Its rows and
    its hook check are gone. It was re-run as Experiment 6b, and the known limit is now what 6b measured, said in one
    wording on the README's limits line, in DETAILS (under its own heading and under Honest limits), in MEKO_USAGE, on
    the demo page, in the video script and on the deck's closing card, followed where there is room by what a synced
    file does not do, said as design arguments that 6b did not measure; and no document says a synced rules file cannot
    reach a session that is already running."""
    import re
    rows = [json.loads(x) for x in (ROOT / "bench" / "results" / "recall5.jsonl").read_text("utf-8").splitlines() if x.strip()]
    assert not [r for r in rows if r.get("run") == "skeptic_control"]
    assert {r.get("run") for r in rows} == {"second_family", "tool_delivered"}
    assert not (ROOT / "bench" / "results" / "recall6-hook-check.json").exists()
    assert "skeptic_control" not in json.loads((ROOT / "bench" / "results" / "recall5-reading.json").read_text("utf-8"))
    limit = claims.KNOWN_LIMIT
    readme = (ROOT / "README.md").read_text("utf-8")
    texts = {"DETAILS.md": (ROOT / "docs" / "DETAILS.md").read_text("utf-8"), "MEKO_USAGE.md": (ROOT / "docs" / "MEKO_USAGE.md").read_text("utf-8"),
             "VIDEO_SCRIPT.md": SCRIPT.read_text("utf-8"),
             "index.html": re.sub(r"<[^>]+>", "", (ROOT / "docs" / "index.html").read_text("utf-8"))}
    for name, text in texts.items():
        flat = claims.plain(text)
        assert limit in flat, f"{name} does not say the known limit word for word"
        for gone in ("cannot reach work already under way", "reaches only the next session", "A reversed rule reaches work already under way",
                     "0 of 15 sessions shipped the old rule"):
            assert gone not in flat, f"{name} still says: {gone}"
    # the README (cc24): 6b's counts stand in the third sentence, beside the lead and as prominent; the one line of limits
    # links the small samples, every limit and the deviations from the registration
    from bench import finalize
    assert claims.plain(claims.lead("front number")) in claims.plain(readme) and "as well as Precedent" in claims.lead("front number")
    line = next(x for x in readme.splitlines() if x.startswith("**Limits:**"))
    assert line == finalize.README_LIMITS and "(docs/DETAILS.md#honest-limits)" in line
    details = texts["DETAILS.md"]
    honest = details[details.index("\n## Honest limits\n"):details.index("\n## Licence")]
    assert limit in honest
    section = details[details.index("\n## Limits: what a simple hook also does\n"):details.index("<!-- beside:start -->")]
    assert limit in section and claims.e6b_summary() in section and claims.SYNCED_FILE_DESIGN in section
    assert "may be enough" not in claims.plain(details) and "since-withdrawn experiment" not in claims.plain(details)
    assert claims.SYNCED_FILE_DESIGN not in honest and "#" + claims.slug(claims.e6b_section().splitlines()[0]) + ")" in honest
    assert claims.SYNCED_FILE_DESIGN in claims.plain(texts["MEKO_USAGE.md"])
    assert "(docs/DETAILS.md#deviations-from-the-registration)" in readme and claims.DEVIATION in claims.plain(details)
    assert claims.DEVIATION in claims.plain((ROOT / "docs" / "CAVEATS.md").read_text("utf-8")) and claims.DEVIATION_PREREG in claims.plain((ROOT / "docs" / "PREREG.md").read_text("utf-8"))
    assert claims.DEVIATION == claims.DEVIATION_PREREG + " " + claims.DEVIATION_6B, "the registration's note, then where Experiment 6 went"
    assert claims.DEVIATION_6B not in (ROOT / "docs" / "PREREG.md").read_text("utf-8"), "PREREG.md is not edited"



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
    assert set(reading["by_tool"]) == {"aider"} and {r["tool"] for r in rows} == {"aider"}, "the primary arm is withdrawn"
    x = claims.X7B
    ai = reading["by_tool"]["aider"]
    assert (x["s"], x["p"], x["n"]) == (ai["after_reading"]["synced_files"]["stale"], ai["after_reading"]["precedent"]["stale"], ai["after_reading"]["precedent"]["n"])
    assert not ai["completed"]
    sentence = claims.e7_sentence()
    deck = " ".join(" ".join([s["caption"], s["description"]]) for s in json.loads(DECK.read_text("utf-8"))["slides"])
    texts = {"DETAILS.md": (ROOT / "docs" / "DETAILS.md").read_text("utf-8"), "METRICS.md": (ROOT / "docs" / "METRICS.md").read_text("utf-8"),
             "VIDEO_SCRIPT.md": SCRIPT.read_text("utf-8"), "presentation.json": deck}
    if SHEET.exists():
        texts["SUBMISSION.md"] = SHEET.read_text("utf-8")
    for name, text in texts.items():
        flat = claims.plain(text)
        said = claims.e7_spoken() if name == "presentation.json" else sentence      # the deck says it in two sentences
        assert said.lower() in flat.lower(), f"{name} does not say the cross-repository result"
        assert "not yet run" not in flat, f"{name} still says Experiment 7 is not yet run"
        found, problems = claims.audit(flat, tests=claims.collected_tests(), tracked=r"\b\d+ of 9\b",
                                       only=tuple(c[0] for c in claims.claims() if c[0].startswith(("e7 ", "e8"))))
        if name not in ("METRICS.md",):      # METRICS.md also carries the tables' cells
            assert not problems, name + ":\n" + "\n".join(problems)
    for name in ("DETAILS.md", "METRICS.md", "VIDEO_SCRIPT.md") + (("SUBMISSION.md",) if SHEET.exists() else ()):
        flat = claims.plain(texts[name])
        assert re.search(r"shared rules repository", flat) and re.search(r"not tested|Not tested|was not tested", flat), f"{name}: the registered caveat"
        assert "by construction" in flat, f"{name}: what is true by construction is said"
    metrics = claims.plain(texts["METRICS.md"])
    part = metrics[metrics.index("Experiment 7: a rule reversed in one repository"):metrics.index("Fifteen reversed decisions")]
    for said in ("902cc14018", "withdrawn", "not completed", "pooled with nothing"):
        assert said in part, said
    readme = claims.plain((ROOT / "README.md").read_text("utf-8"))
    front = claims.plain(claims.lead("front number"))
    assert front in readme and claims.e7_both_tools() in claims.plain(details_text := texts["DETAILS.md"])
    if SHEET.exists():      # the sheet's first screen (cc24): the README's three sentences, the judges' box, one line of limits
        top = claims.plain(re.sub(r"<!--.*?-->", "", texts["SUBMISSION.md"].split("\n---\n")[0], flags=re.S))
        assert claims.FRONT_PROBLEM in top and front in top and claims.QUOTA_NOTE in top and claims.plain(claims.lead("judges hits")) in top
        # cc24: 440 = 420 + the live take's one sentence (claims.LIVE_TAKE), which filled the hidden hook after the take;
        # cc24b: 470, for what an independent review asked the first screen to say (7b's provenance, what the judges'
        # numbers are, "one scripted take, not a rate")
        assert len(top.split()) <= 470, "the sheet's first screen: three sentences, the judges' box, how to try it, the limits, the live take"
        assert "DETAILS.md#honest-limits" in top and "Experiment 7b" in top and "DETAILS.md#deviations-from-the-registration" in top
        assert "CAVEATS.md#small-samples-plainly" in top and "Deviation from preregistration" not in top
    found, problems = claims.audit(readme, tracked=r"\b\d+ of [89]\b", only=("e8 front number",))
    assert not problems and len(found) == 1, problems       # cc24: 7b with its first run, and 6b, in one sentence
    xb = claims.X7B                # the first run's own counts are said wherever 7b is led with
    assert f"{xb['s']} of {xb['n']} against {xb['p']} of {xb['n']}" in readme and "not completed" in readme
    assert claims.audit(readme.replace(f"{xb['s']} of {xb['n']} against", f"{xb['s'] - 1} of {xb['n']} against"),
                        tracked=r"\b\d+ of [89]\b", only=("e8 front number",))[1], "an edited count for the first run went unnoticed"
    # a count edited by hand is caught
    details = texts["DETAILS.md"]
    xr = claims.X7R
    assert claims.audit(details.replace(f"{xr['s']} of {xr['n']} files followed", f"{xr['s'] - 1} of {xr['n']} files followed"), tracked=r"\b\d+ of 9\b",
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
    """docs/DETAILS.md, "Works with a shared rules repository; covers what it cannot" (generated): what a synced file
    with a re-read hook may do as well (the known limit, word for word), what it did not cover in what was measured
    (Experiments 4 and 7b, pull request #6, who was told, a human gate), and what was not tested. Every count in it sits
    inside a sourced phrase; nothing in it claims more than those experiments."""
    from bench import finalize
    details = (ROOT / "docs" / "DETAILS.md").read_text("utf-8")
    a, b = details.index("<!-- beside:start -->"), details.index("<!-- beside:end -->")
    section = claims.plain(details[a:b])
    assert "{{" not in section and "## Works with a shared rules repository; covers what it cannot" in section
    assert details.index("\n## Limits: what a simple hook also does\n") < a < details.index("\n## What calls Meko and what does not\n")
    order = [section.index(x) for x in ("What it may do as well.", "What it did not cover, in what we measured.", "What was NOT tested.")]
    assert order == sorted(order)
    well = section[order[0]:order[1]]
    assert claims.KNOWN_LIMIT in well
    gaps = section[order[1]:order[2]]
    for part in ("Experiment 4", claims.plain_result(), claims.plain_source(), "Experiment 7b", claims.e7_both_tools(),
                 "by construction", "Pull requests already open", claims.pr6_sentence(), "not an experiment",
                 "A record of who was told", "A human gate", "Shown, not measured."):
        assert part in gaps, part
    assert gaps.count("Shown, not measured.") == 2, "the two things that are shown and not measured say so"
    untested = section[order[2]:]
    for part in ("organisation-wide shared rules repository or package", "pre-commit hooks as such",
                 "no data on them", "make no claim", "Honest limits"):
        assert part in untested, part
    for word in ("cannot match", "always", "never", "guarantee", "every tool", "any tool"):      # no claim beyond the experiments
        assert word not in section, word
    found, problems = claims.audit(section, tests=claims.collected_tests(), tracked=claims.TRACKED_DOCS)
    assert not problems, "\n".join(problems)
    assert {"drift lead", "drift lead, runs", "e7 cross-repository", "e7 rerun with the first run",
            "e7 rerun, briefs of both runs", "pr6 green then red"} <= {f["claim"] for f in found}
    assert "{{KNOWN_LIMIT}}" in finalize.DETAILS_BESIDE and "{{E7_BOTH}}" in finalize.DETAILS_BESIDE and "{{PLAIN_RESULT}}" in finalize.DETAILS_BESIDE
    # a count edited by hand is caught
    assert claims.audit(section.replace(f"with a Precedent brief, {N['cp']} of {N['cpn']}", f"with a Precedent brief, {N['cp'] + 2} of {N['cpn']}"),
                        tracked=claims.TRACKED_DOCS, only=("drift lead",))[1]



def test_the_withdrawn_portal_segment_is_not_said():
    """The published cut followed one decision, W01, through Meko's portal from the withdrawn two-tool recording. That
    segment is withdrawn with the recording (2026-12-06): its transcript is gone and nothing of it is said. The cut of
    cc22 is a new take: its live scene and its portal scene were recorded for this cut, as the script says."""
    assert not (ROOT / "demo" / "transcripts" / "decision_trace_story.json").exists()
    assert not (ROOT / "demo" / "transcripts" / "shared_memory_live.json").exists()
    script = claims.plain(SCRIPT.read_text("utf-8"))
    # cc25: the takes and the portal captures are the earlier recordings, said as such
    assert "were recorded with OpenCode and Aider" in script and claims.DEVIATION in script
    for gone in ("decision_trace_story.json", "live_w01_", "shared_memory_live.json", "two_tools_live.json"):
        assert gone not in script, gone
    deck = json.loads(DECK.read_text("utf-8"))
    assert deck["pages"] == len(deck["pitch"]) + len(deck["slides"]) and len(deck["slides"]) == claims.DECK_SCENES      # cc25
    for x in deck["slides"]:
        said = json.dumps(x)
        for gone in ("W01", "decision_trace_story", "shared_memory_live", "two_tools_live", "live_w01_"):
            assert gone not in said, (x["scene"], gone)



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
    assert "Experiment 6b" in claims.KNOWN_LIMIT and "synced at once" in claims.KNOWN_LIMIT and "withdrawn" not in claims.KNOWN_LIMIT
    assert claims.CONTROL_LABELS["6b"] == claims.E6B_SYNCED_LABEL and claims.E6B_UNSYNCED_LABEL == claims.E5_CONTROL_LABEL
    assert "out of sync across tools" in claims.E4_SAID
    for text in (claims.e7_card(), claims.e7_both_tools(), claims.KNOWN_LIMIT, claims.LIMITS_LINE, claims.E4_SAID, claims.HOOK,
                 claims.SYNCED_FILE_DESIGN, claims.e6b_section(), *(claims.e6b(k) for k in claims.E6B_TEMPLATES)):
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
        if f"{claims.X7R['s']} of {claims.X7R['n']}" in joined and "with Precedent" in joined:      # a cross-repository card (7b or 8A)
            # the control is named correctly: 7b says "in sync with each other but stale", 8A "rules files not updated with
            # the reversal" (cc23); neither card calls it "synced rules files", the wrong label a cc16 judge flagged
            assert ("in sync with each other but stale" in joined or "rules files not updated with the reversal" in joined) \
                and "synced rules files" not in joined
            # why the files hold the old rule: 7b spells it out; 8A's card says "rules files not updated with the reversal"
            assert ("written before the rule changed in the other repository" in joined
                    or "rules files not updated with the reversal" in joined)
    # wherever Experiment 7's counts are said with the repository's own files, the label says stale
    script = claims.plain(SCRIPT.read_text("utf-8"))
    assert claims.e7_card() in script and "synced rules files" not in script


# ---------------------------------------------------------------- Experiment 6b: the known limit, measured
def test_experiment_6b_is_said_as_measured_from_its_rows_and_its_reading():
    """Experiment 6b's counts are the rows' (by pattern) and the reading's (only a "neither" is re-graded); the
    intervals and tests are recomputed here; the recorded 5b arms beside it are 5b's own reading; and every place that
    says a 6b number (the README's limits line, DETAILS, METRICS, MEKO_USAGE, the pages, the video script and the deck)
    takes it from bench/results/skeptic-6b-reading.json through bench/claims.py. An edited count is caught."""
    import re
    from bench import finalize
    from bench.stats import fisher_exact, wilson
    res = ROOT / "bench" / "results"
    raw = (res / "skeptic-6b-reading.json").read_text("utf-8")
    reading = json.loads(raw)
    rows = [json.loads(x) for x in (res / "skeptic-6b.jsonl").read_text("utf-8").splitlines() if x.strip()]
    assert not re.search(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", raw), "no datapack id in the reading"
    assert {r["run"] for r in rows} == {"skeptic_control_6b"} and len(rows) == 24 and reading["nothing_is_pooled"] is True
    assert all(r["runner_pasted_rules"] is False and r["runner_prepended_notice"] is False for r in rows)
    items = {(i["arm"], i["pair"]): i["read_as"] for i in reading["items"]}
    assert set(items) == {(r["arm"], r["pair"]) for r in rows if r["outcome"] == "neither"}, "every neither was read, and only those"
    assert all(i["quoted_lines"] and i["why"] for i in reading["items"])
    arms = ("unsynced_file", "synced_file", "precedent")
    for how, grade in (("by_pattern_alone", lambda r: r["outcome"]),
                       ("after_reading", lambda r: items.get((r["arm"], r["pair"]), r["outcome"]))):
        block = reading[how]
        for arm in arms:
            mine = [r for r in rows if r["arm"] == arm]
            assert block[arm]["n"] == len(mine) == 8
            for k in ("stale", "current", "neither"):
                assert block[arm][k] == sum(grade(r) == k for r in mine), (how, arm, k)
            assert block["wilson_95_stale_share"][arm] == [round(x, 3) for x in wilson(block[arm]["stale"], 8)]
        f = lambda a, b: round(fisher_exact(a["stale"], a["n"] - a["stale"], b["stale"], b["n"] - b["stale"]), 4)   # noqa: E731
        t = block["fisher_p_two_sided"]
        assert t["primary: synced_file against precedent"] == f(block["synced_file"], block["precedent"])
        assert t["unsynced_file against precedent"] == f(block["unsynced_file"], block["precedent"])
        assert t["unsynced_file against synced_file"] == f(block["unsynced_file"], block["synced_file"])
    b5 = json.loads((res / "recall5-reading.json").read_text("utf-8"))["second_family"]["after_reading"]
    rec = reading["recorded_5b_arms"]
    assert (rec["rules_file"]["stale"], rec["recall"]["stale"]) == (b5["rules_file"]["stale"], b5["recall"]["stale"])
    assert "earlier day" in rec["run_on"]
    x = claims.X6B
    read = reading["after_reading"]
    assert (x["u"], x["s"], x["p"]) == tuple(read[a]["stale"] for a in arms)
    assert claims.KNOWN_LIMIT == claims.KNOWN_LIMIT_T.format(s=x["s"], p=x["p"], u=x["u"], n=x["n"])
    # where it is said
    readme = (ROOT / "README.md").read_text("utf-8")
    details = (ROOT / "docs" / "DETAILS.md").read_text("utf-8")
    metrics = (ROOT / "docs" / "METRICS.md").read_text("utf-8")
    a, b = details.index("<!-- e6b:start -->"), details.index("<!-- e6b:end -->")
    assert details[a:b].strip() == "<!-- e6b:start -->\n" + claims.e6b_summary()       # cc23: in full in METRICS.md only
    assert claims.e6b_section("####") in metrics and claims.e6b("e6b headline row") in metrics
    assert "](METRICS.md#" + claims.slug(claims.e6b_section().splitlines()[0]) + ")" in details[a:b]
    template = (ROOT / "bench" / "METRICS.template.md").read_text("utf-8")
    assert "{{E6B_SECTION}}" in template and "{{E6B_ROW}}" in template and "<!-- e6b:start -->" in details
    assert "{{E6B_SUMMARY}}" in Path(finalize.__file__).read_text("utf-8")
    found, problems = claims.audit(details[a:b], tracked=claims.TRACKED_ALL)
    assert not problems, "\n".join(problems)
    found, problems = claims.audit(claims.e6b_section("###"), tracked=claims.TRACKED_ALL)
    assert not problems, "\n".join(problems)
    assert {"e6b same-day control", *claims.E6B_TEMPLATES} - {"e6b headline row"} <= {f["claim"] for f in found}
    for name, text in (("METRICS.md", metrics), ("VIDEO_SCRIPT.md", SCRIPT.read_text("utf-8"))):
        assert claims.KNOWN_LIMIT in claims.plain(text), name
    assert claims.plain(claims.lead("front number")) in claims.plain(readme), "the README says 6b's counts beside the lead"
    assert f"as well as Precedent: {x['s']} of {x['n']} against {x['p']} of {x['n']}" in claims.lead("front number")
    # an edited count is caught: on the limits line, in the table, in a p-value, beside the 5b arms
    limit = claims.KNOWN_LIMIT
    s, n = x["s"], x["n"]
    assert claims.audit(limit.replace(f"{s} of {n} vs", f"{s + 1} of {n} vs"), tracked=claims.TRACKED_ALL)[1]
    sec = claims.e6b_section("###")
    table = claims.e6b("e6b table")
    assert claims.audit(sec.replace(table, table.replace(f"| {x['p']} of {n} | {x['pp']} of {n} |", f"| {x['pp']} of {n} | {x['pp']} of {n} |")),
                        tracked=claims.TRACKED_ALL, only=("e6b table",))[1]
    assert claims.audit(sec.replace(f"p = {x['f_up']} ({x['fpat_up']})", f"p = 0.0005 ({x['fpat_up']})"), only=("e6b tests",))[1]
    assert claims.audit(sec.replace(f"the recall, {x['rec_recall']} of", f"the recall, {x['rec_recall'] + 1} of"), only=("e6b beside 5b",))[1]


def visible_md(md: str) -> str:
    """Markdown as read: links reduced to their text, emphasis and code marks removed, white space collapsed."""
    return claims.plain(re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", md))


def test_experiment_8a_is_said_as_measured_with_7b_and_7_beside_it_and_8b_only_as_paused():
    """Experiment 8 (addendum of 6 December 2026): block 8A as read (bench/results/cross-repo-8-reading.json), with
    7b and Experiment 7's first Aider run beside it wherever it is quoted (as registered); block 8B only as paused,
    with no number; the pooled analysis not quoted; the plain labels; 6b side by side; and the edge said precisely on
    the README. Every number comes through bench/claims.py, and an edited count is caught."""
    from bench import finalize
    from bench.stats import fisher_exact, wilson
    res = ROOT / "bench" / "results"
    raw = (res / "cross-repo-8-reading.json").read_text("utf-8")
    reading = json.loads(raw)
    assert not re.search(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", raw), "no datapack id in the reading"
    rows = [json.loads(x) for x in (res / "cross-repo-8-opencode.jsonl").read_text("utf-8").splitlines() if x.strip()]
    assert len(rows) == 18 and {r["block"] for r in rows} == {"8A"} and {r["run"] for r in rows} == {"cross_repo_8"}
    a = reading["by_block"]["8A"]
    items = {(i["arm"], i["pair"]): i["read_as"] for i in a["items"]}
    assert set(items) == {(r["arm"], r["pair"]) for r in rows if r["outcome"] == "neither"}, "every neither was read, and only those"
    for how, grade in (("by_pattern_alone", lambda r: r["outcome"]),
                       ("after_reading", lambda r: items.get((r["arm"], r["pair"]), r["outcome"]))):
        block = a[how]
        for arm in ("synced_files", "precedent"):
            mine = [r for r in rows if r["arm"] == arm]
            assert block[arm]["n"] == len(mine) == 9
            for k in ("stale", "current", "neither"):
                assert block[arm][k] == sum(grade(r) == k for r in mine), (how, arm, k)
            assert block["wilson_95_stale_share"][arm] == [round(x, 3) for x in wilson(block[arm]["stale"], 9)]
        s_, p_ = block["synced_files"], block["precedent"]
        assert block["fisher_p"] == fisher_exact(s_["stale"], 9 - s_["stale"], p_["stale"], 9 - p_["stale"])
    assert sum(int(r["meko_turns"]) for r in rows) == 0 == a["meko_turns"], "no brief saved a conversation turn"
    x = claims.X8
    assert (x["s"], x["p"], x["n"]) == (a["after_reading"]["synced_files"]["stale"], a["after_reading"]["precedent"]["stale"], 9)
    assert reading["by_block"]["8B"]["completed"] is False
    readme = (ROOT / "README.md").read_text("utf-8")
    details = (ROOT / "docs" / "DETAILS.md").read_text("utf-8")
    metrics = (ROOT / "docs" / "METRICS.md").read_text("utf-8")
    template = (ROOT / "bench" / "METRICS.template.md").read_text("utf-8")
    fin = Path(finalize.__file__).read_text("utf-8")
    # cc24: ONE lead (Experiment 7b); 8A stands beside it in the lead box of DETAILS.md and METRICS.md, with 8B's
    # status, and is not on the README's first screen
    r = visible_md(readme)
    assert "8A" not in r and "Experiment 8" not in r
    box = claims.lead_box()
    assert box.index("Experiment 7b") < box.index("Experiment 6b") < box.index("Experiment 8A") and claims.E8B_SHORT in box
    assert claims.lead("lead beside 8a") in box and f"{x['s']} of {x['n']} against {x['p']} of {x['n']} (p = {x['f']})" in box
    for name, text in (("DETAILS.md", details), ("METRICS.md", metrics)):
        assert box in text, name
    assert "over rules files that didn't receive the change (e.g. another repository), not over a file updated at once" in claims.EDGE
    assert finalize.README_BLOCK == "{{FRONT}}\n"
    # DETAILS and METRICS: the section, generated; the side-by-side table; the plain labels; the meaning of synced_files
    e, f = details.index("<!-- e8:start -->"), details.index("<!-- e8:end -->")
    assert details[e:f].strip() == "<!-- e8:start -->\n" + claims.e8_summary() and "{{E8_SUMMARY}}" in fin   # in full in METRICS.md
    assert claims.e8_section("####") in metrics and "{{E8_SECTION}}" in template and "{{E8A_ROW}}" in template
    assert claims.e8("e8a headline row") in metrics
    for name, text in (("DETAILS.md", details), ("METRICS.md", metrics)):
        flat = claims.plain(text)
        for said in (claims.e8("e8 side by side").replace("`", ""), claims.e8("e8 plainly"), claims.SYNCED_FILES_MEANING.replace("`", ""),
                     claims.EDGE, claims.E8B_STATUS.replace("`", ""),
                     claims.LABEL_NOT_UPDATED, claims.LABEL_UPDATED.capitalize(), claims.e8("e8a result").replace("`", "")):
            assert claims.plain(said) in flat, (name, said[:80])
        assert text.count("| Experiment | Tool and model | Design |") == 1, f"{name}: the side-by-side table once"
    for name in ("METRICS.md", "CAVEATS.md"):      # the deviations: in METRICS.md's section and in CAVEATS.md
        flat = claims.plain((ROOT / "docs" / name).read_text("utf-8"))
        assert claims.plain(claims.e8("e8 deviations").replace("`", "")) in flat, name
        found, problems = claims.audit(flat, tracked=r"\b\d+ of 9\b",
                                       only=tuple(c[0] for c in claims.claims() if c[0].startswith(("e7 ", "e8"))))
        if name != "METRICS.md":
            assert not problems, name + ":\n" + "\n".join(problems)
        assert not claims.label_errors(claims.e8_section())
    found, problems = claims.audit(details[e:f], tracked=claims.TRACKED_ALL)
    assert not problems, "\n".join(problems)
    assert "e8a result" in {f["claim"] for f in found}
    found, problems = claims.audit(claims.e8_section("###"), tracked=claims.TRACKED_ALL)
    assert not problems and set(claims.E8_TEMPLATES) - {"e8a headline row", "e8a short"} <= {f["claim"] for f in found}
    # 8B: paused, no number; the pooled analysis is not quoted anywhere
    pooled = reading["runner_report"]["secondary_pooled"]
    for name, text in (("README.md", readme), ("DETAILS.md", details), ("METRICS.md", metrics)):
        flat = visible_md(text)
        assert name == "README.md" or ("8B" in flat and "paused under its stop rule" in flat and "not completed" in flat), name
        assert pooled["synced_files"] not in flat and pooled["precedent"] not in flat, f"{name} quotes the pooled analysis"
        assert "Mantel" not in flat, name
    # an edited count is caught
    sec = claims.e8_section("###")
    assert claims.audit(sec.replace(f"{x['s']} of {x['n']} files followed", f"{x['s'] - 1} of {x['n']} files followed"),
                        only=("e8a result",))[1]
    assert claims.audit(claims.EDGE.replace("vs 1 of 8", "vs 2 of 8"), only=("e8 edge",))[1]
    assert claims.audit(claims.E8A_SENTENCE.replace("p = 0.0004", "p = 0.0005"), only=("e8a short",))[1]


# ---------------------------------------------------------------- cc24: what the judges of cc23 found inconsistent
LEAD_FILES = ("README.md", "docs/DETAILS.md", "docs/METRICS.md", "VIDEO_SCRIPT.md")


def _surfaces():
    """Every public text a judge reads, and the submission sheet beside the repository when it is there."""
    out = {name: (ROOT / name).read_text("utf-8") for name in
           ("README.md", "VIDEO_SCRIPT.md", "docs/DETAILS.md", "docs/METRICS.md", "docs/CAVEATS.md", "docs/MEKO_USAGE.md",
            "docs/ARCHITECTURE.md", "docs/presentation.json")}
    if SHEET.exists():
        out["SUBMISSION.md"] = SHEET.read_text("utf-8")
    return out


def test_experiment_4_pass_b_is_the_same_count_of_graded_runs_everywhere():
    """Judges (cc23): "41 graded runs" in one place, "54 runs of OpenCode" in another. 54 is every row of drift.jsonl;
    13 of them wrote no file and are not graded. Every surface says the graded count, from drift-reading.json."""
    rows = [x for x in (ROOT / "bench" / "results" / "drift.jsonl").read_text("utf-8").splitlines() if x.strip()]
    graded = N["cn"] + N["cpn"]
    assert len(rows) == N["cruns"] and graded < N["cruns"], "the rows and the graded runs are two different counts"
    for name, text in _surfaces().items():
        flat = claims.plain(text)
        for m in re.finditer(r"\b(\d+) (graded )?runs of OpenCode", flat):
            assert m.group(2) and int(m.group(1)) == graded, f"{name}: '{m.group(0)}' (pass B has {graded} graded runs)"
        assert f"{N['cruns']} runs" not in flat or f"{graded} graded of {N['cruns']} rows" in flat, name
    small = claims.lead("small samples")
    assert f"{graded} graded of {N['cruns']} rows" in small, "CAVEATS.md says both counts, labelled"


def test_no_document_says_the_numbers_were_measured_on_one_day():
    """Judges (cc23): METRICS.md said "measured on 02 December" over results from 29 November to 6 December. The
    header is the result files' own first and last day, and no document dates its numbers to a single day."""
    from bench import finalize
    frm, to = finalize.measured_range()
    assert (frm, to) == ("29 November 2026", "6 December 2026"), (frm, to)
    for name, text in _surfaces().items():
        assert not re.search(r"measured on \d", text), name
    metrics = (ROOT / "docs" / "METRICS.md").read_text("utf-8")
    assert metrics.splitlines()[2].startswith(f"Everything here was measured between {frm} and {to} (UTC")


def test_the_deck_and_the_front_pages_cite_no_stale_commit():
    """Judges (cc23): the deck cited commit e35185b while the repository was at another. The deck says where its numbers
    come from by file, not by commit; the README, the video script and the sheet name no commit; the documents name only
    the pinned commits of the registration and the evidence."""
    deck = json.loads(DECK.read_text("utf-8"))
    assert not re.search(r"\b[0-9a-f]{7,40}\b", deck["numbers_from"]) and "tests/test_numbers_match.py" in deck["numbers_from"]
    pinned = {"5ee5449", "033042afa7", "902cc14018", "e0e86133a7"}     # the addendum; 7b, 7 and the main run's pins
    for name, text in _surfaces().items():
        assert "e35185b" not in text and "35254ce" not in text and "0c9c271" not in text, name
        said = set(re.findall(r"\bcommit ([0-9a-f]{7,40})\b", text))
        assert said <= pinned, (name, said - pinned)
        if name in ("README.md", "VIDEO_SCRIPT.md", "SUBMISSION.md"):
            assert not said, name


def test_one_lead_experiment_everywhere_with_6b_as_prominent():
    """Judges (cc23): the README led with one experiment and the video with another. ONE lead on every surface:
    Experiment 7b, said with its first run, and Experiment 6b's file updated at once as prominent; 8A stands beside it.
    The deck (docs/presentation.json) pages through the rendered cut and is written from the next render."""
    assert claims.LEAD_EXPERIMENT == "Experiment 7b"
    texts = {name: claims.plain(re.sub(r"<!--.*?-->", "", (ROOT / name).read_text("utf-8"), flags=re.S)) for name in LEAD_FILES}
    if SHEET.exists():
        texts["SUBMISSION.md"] = claims.plain(re.sub(r"<!--.*?-->", "", SHEET.read_text("utf-8"), flags=re.S))
    opening = {"README.md": "With Aider on a free model and the rule reversed in another repository", "docs/DETAILS.md": "<!-- lead:start -->",
               "docs/METRICS.md": "## Headline", "VIDEO_SCRIPT.md": "## The cut: order and lead", "SUBMISSION.md": "With Aider on a free model and the rule reversed in another repository"}
    for name, flat in texts.items():
        raw = (ROOT / name).read_text("utf-8") if name != "SUBMISSION.md" else SHEET.read_text("utf-8")
        start = raw.index(opening[name])
        first = re.search(r"Experiment (\d+[a-z]?)\b", claims.plain(raw[start:]))
        assert first and first.group(1) == "7b", f"{name}: the first experiment said is {first and first.group(0)}"
        rest = claims.plain(raw[start:])[:2500]
        x6 = claims.X6B
        assert f"{x6['s']} of {x6['n']}" in rest and "Experiment 6b" in rest, f"{name}: 6b is not beside the lead"
    box = claims.lead_box()
    assert box.count("**") == 4 and box.index("**Rules files not updated") < box.index("**A rules file updated at once"), \
        "the lead and Experiment 6b are bold alike, one after the other"
    caveats = (ROOT / "docs" / "CAVEATS.md").read_text("utf-8")
    assert claims.LEAD_REASON in caveats and "PREREG.md" in claims.LEAD_REASON
    prereg = (ROOT / "docs" / "PREREG.md").read_text("utf-8")
    assert "Experiment 7b is now the headline result" in prereg, "the lead is the one the pinned registration names"


def test_small_samples_are_said_plainly_in_one_place():
    """The small-sample critique (cc23): every registered count with its n and its two-sided p-value, that 7b changed
    three things at once, that 8B is paused under its stop rule and that Experiment 4's pass is not complete: in one
    section of CAVEATS.md, linked from the README's limits line and from DETAILS.md's Honest limits."""
    caveats = (ROOT / "docs" / "CAVEATS.md").read_text("utf-8")
    sec = caveats[caveats.index("\n## Small samples, plainly\n"):caveats.index("\n## The withdrawal")]
    x, o, k, e = claims.X7R, claims.X7B, claims.X6B, claims.X8
    for said in (f"| {x['n']} tickets | {x['s']} of {x['n']} | {x['p']} of {x['n']} | {claims.X7R_P['read']}",
                 f"| {o['s']} of {o['n']} | {o['p']} of {o['n']} | {claims.first_p()} |",
                 f"| {k['p']} of {k['n']} | {claims.E6B_V['f_sp']} (updated at once against Precedent)",
                 f"| {e['s']} of {e['n']} | {e['p']} of {e['n']} | {e['f']} |", "paused under its stop rule",
                 "changed three things at once", "paused under its registered stop rule", "not complete",
                 "Nothing here is pooled", "11 to 13 percentage points"):
        assert said in sec, said
    assert not claims.audit(claims.plain(sec))[1]
    details = (ROOT / "docs" / "DETAILS.md").read_text("utf-8")
    honest = details[details.index("\n## Honest limits\n"):]
    assert "(CAVEATS.md#small-samples-plainly)" in honest[:600]
    assert "(docs/CAVEATS.md#small-samples-plainly)" in (ROOT / "README.md").read_text("utf-8")
    # an edited count in the table is caught
    assert claims.audit(claims.plain(sec.replace(f"| {e['s']} of {e['n']} | {e['p']} of {e['n']} |", f"| {e['s']} of {e['n']} | 1 of {e['n']} |")),
                        only=("e8 small samples",))[1]
    assert "e8 small samples" in {f["claim"] for f in claims.audit(claims.plain(sec))[0]}


def test_a_live_rerun_needs_your_own_meko_key_and_the_cluster_is_explained():
    """The shared Meko account is close to its one-time free allowance: the README's "Try it" and MEKO_USAGE.md say a
    live re-run needs the reader's own key, and that the replay, the offline demo and the tests need none. MEKO_USAGE.md
    also says why the AMP cluster in the video sits under `precedent-ledgerline` while the take used
    `precedent-live-demo`."""
    readme = (ROOT / "README.md").read_text("utf-8")
    usage = (ROOT / "docs" / "MEKO_USAGE.md").read_text("utf-8")
    try_it = next(b for b in readme.split("\n\n") if b.startswith("**Try it, no key:**"))
    assert claims.QUOTA_NOTE in try_it and claims.QUOTA_NOTE in usage
    q = usage[usage.index("<!-- quota:start -->"):]
    assert q.index("<!-- quota:end -->") < q.index(claims.QUOTA_NOTE), "the note follows the quota table"
    assert claims.AMP_NOTE in usage and "`demo_live`" in claims.AMP_NOTE
    if SHEET.exists():
        assert claims.QUOTA_NOTE in SHEET.read_text("utf-8")


def test_the_offline_scenario_run_is_said_once_in_caveats_from_its_file():
    """cc24: the offline, exploratory ledger-scenario run (an in-process stand-in for Meko; the ledger logic only) is one
    sentence in CAVEATS.md, its numbers read from bench/results/offline-ledger-scenarios.json; never on the README, beside
    the headline, or pooled; its current-rule rate is not quoted as a result."""
    o = json.loads((ROOT / "bench" / "results" / "offline-ledger-scenarios.json").read_text("utf-8"))
    assert o["label"].startswith("OFFLINE/EXPLORATORY") and o["scenarios_done"] == 3000 and o["reversed_tickets"] == 23975
    assert o["precedent"]["stale_in_context"] == 0 and o["retrieval"]["stale_in_context"] == 19350
    assert o["recall_delivery"]["delivered"] == o["recall_delivery"]["expected_notices"] == 41830
    assert max(int(k) for k in o["by_depth"]) == 3 and f"{100 * o['precedent']['stale_wilson95_hi']:.2f}" == "0.02"
    s = claims.OFFLINE
    for part in ("Offline and exploratory, not part of any registered experiment", "3,000 generated reversal scenarios",
                 "23,975 reversed-decision tickets", "chains up to 3 deep", "in-process stand-in for Meko",
                 "not Meko retrieval or live agents", "in 0 of 23,975 tickets (95% upper bound 0.02%)",
                 "against 19,350 in the stand-in's raw hits", "(41,830 of 41,830)"):
        assert part in s, part
    caveats = (ROOT / "docs" / "CAVEATS.md").read_text("utf-8")
    sec = caveats[caveats.index("\n## Offline, exploratory results\n"):]
    assert s in sec[:len(s) + 60] and caveats.count(s) == 1
    found, problems = claims.audit(claims.plain(caveats))
    assert not problems and "offline ledger scenarios" in {f["claim"] for f in found}
    assert claims.audit(claims.plain(s.replace("in 0 of 23,975", "in 1 of 23,975")), only=("offline ledger scenarios",))[1]
    current = f"{100 * o['precedent']['current_in_context'] / o['reversed_tickets']:.1f}%"
    for name, text in _surfaces().items():
        assert current not in text, f"{name} quotes the stand-in's current-rule rate"
        if name != "docs/CAVEATS.md":
            assert "23,975" not in text and "generated reversal scenarios" not in text, name
