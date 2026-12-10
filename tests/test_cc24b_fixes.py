"""cc24b: the fixes an independent review asked for, each pinned so it cannot come back.

1. 7b's provenance said plainly: registered before it ran, made the headline after its result was known.
2. The live-demo workflow: both runs linked by what they are; no "only run so far"; no claim that it runs weekly.
3. The judges' table says what the Backstage catch and the self-learning number are.
4. The live take: what OpenCode was given, and "one scripted take, not a rate".
5. 6b and 7b: the same tool and model, a different mechanism and design (no "like-for-like"); the chart legend says
   the 6b bar is the recall notice.
6. The 6b card carries its p-value (checked in the deck, docs/presentation.json).
Nits: the award wording, the earlier take, no internal names in the video script, the 8B status.
"""
import json
import re
from pathlib import Path

from bench import claims

ROOT = Path(__file__).resolve().parents[1]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text("utf-8")


def _public_text() -> dict:
    files = {"README.md": _read("README.md"), "VIDEO_SCRIPT.md": _read("VIDEO_SCRIPT.md"),
             "docs/presentation.json": _read("docs/presentation.json"), "docs/replay.html": _read("docs/replay.html"),
             "docs/headline.svg": _read("docs/headline.svg")}
    for p in sorted((ROOT / "docs").glob("*.md")):
        if not p.name.startswith("PREREG"):          # the registrations are dated records, never rewritten
            files["docs/" + p.name] = p.read_text("utf-8")
    sheet = ROOT.parent / "SUBMISSION.md"
    if sheet.exists():
        files["SUBMISSION.md"] = sheet.read_text("utf-8")
    return files


def test_7b_provenance_is_said_plainly():
    assert "registered before it ran" in claims.LEAD_REASON
    assert "after its result was known" in claims.LEAD_REASON and "primary arm was withdrawn" in claims.LEAD_REASON
    assert claims.FRONT_NUMBER.startswith("With Aider on a free model and the rule reversed in another repository")
    assert "registered before it ran and became the lead after its result was known" in claims.FRONT_NUMBER
    # cc24d (refuter): why 7b became the lead, and the first run named as Experiment 7's Aider part, its own sentence
    assert "when Experiment 7's primary arm was withdrawn (6 December). Its first run (Experiment 7's Aider part, "            "not completed): " in claims.FRONT_NUMBER
    assert "; its first run, not completed:" not in claims.FRONT_NUMBER
    assert "(it became" not in claims.FRONT_NUMBER   # cc24c: provenance is its own plain sentence, not a nested hedge
    for name, text in _public_text().items():
        assert "names it the headline" not in text, name
    assert "after its result was known" in _read("docs/CAVEATS.md")


def test_live_demo_workflow_runs_are_said_truthfully():
    runs = claims.LIVE_DEMO_RUNS
    # cc24d (refuter): the whole workflow is disabled (schedule and manual runs), not only its schedule
    assert runs == ("ran live on 30 November and 7 December 2026; workflow disabled (schedule and manual runs) to "
                    "conserve the free Meko quota during judging")
    assert claims.LIVE_DEMO_RUN2.endswith("/actions/runs/47901142879")
    files = _public_text()
    assert claims.LIVE_DEMO_RUN2 in files["README.md"] and claims.LIVE_DEMO_RUN1 not in files["README.md"]
    for name in ("docs/DETAILS.md", "docs/replay.html"):         # where the workflow itself is described
        assert runs in files[name], name
        assert claims.LIVE_DEMO_RUN2 in files[name], name
    if "SUBMISSION.md" in files:
        assert runs in files["SUBMISSION.md"] and claims.LIVE_DEMO_RUN2 in files["SUBMISSION.md"]
    for name, text in files.items():
        assert "only run so far" not in text, name
        assert "schedule paused" not in text and "schedule is paused" not in text, name
        assert "or the `live-demo` workflow" not in text, name   # cc24d: no offer to run a disabled workflow
        assert "latest successful public run" not in text, name
        for bad in (r"weekly\s+`?live-demo", r"weekly schedule", r"every week", r"Mondays, 06:17"):
            assert not re.search(bad, text, re.I), (name, bad)


def test_judges_table_says_what_the_numbers_are():
    box = claims.judges_box()
    assert "(one replayed query; includes the newly added decision)" in box
    assert "(merged): an offline replay of the review blocks it; a rules file frozen before the reversal flags nothing" in box
    assert "blocked in review, with the reason" not in box


def test_live_take_says_what_the_agent_was_given():
    assert claims.LIVE_TAKE.startswith("One scripted take, not a rate,")
    script = _read("VIDEO_SCRIPT.md")
    assert "which names S01 as replaced" in script
    assert "given only the security lead's note" not in script
    assert "chooses supersede itself" not in _read("docs/presentation.json")


def test_6b_and_7b_are_not_called_a_like_for_like_pair():
    assert "different mechanism and design" in claims.LEAD_REASON
    for name, text in _public_text().items():
        assert "like-for-like" not in text, name
    svg = _read("docs/headline.svg")
    assert "the recall notice to running sessions (right, 6b)" in svg
    assert "With Precedent&#x27;s brief from Meko" not in svg and "With Precedent's brief from Meko<" not in svg


def test_6b_card_carries_its_p_value_and_the_8b_status_is_current():
    deck = json.loads(_read("docs/presentation.json"))
    # cc25: 6b is a panel of the receipts card, the same size as 7b's; each panel carries its own test
    six = next(s for s in deck["slides"] if "Experiment 6b" in " ".join(s.get("on_screen", [])))
    assert any(f"Experiment 6b  ·  {claims.X6B['n']} sessions per arm  ·  Fisher exact p = {claims.X6B['f_sp']}" == x for x in six["on_screen"]), six["on_screen"]
    assert any(f"Fisher exact p = {claims.X7R_P['read']}" in x and "Experiment 7b" in x for x in six["on_screen"]), six["on_screen"]
    assert claims.E8B_SHORT == "8B paused under its stop rule, no resume scheduled, not completed"
    for name, text in _public_text().items():
        assert "one resume scheduled" not in text, name


def test_nits():
    readme = _read("README.md")
    assert "(aiming for the Best use of shared memory award)" in readme and "award: best use" not in readme
    assert "the datapack's own Postgres (SQLite in CI)" not in readme and "Meko AMP Postgres (cluster `precedent-ledger`" in readme
    script = _read("VIDEO_SCRIPT.md")
    assert "during the live take" not in script and "render node" not in script and "cc24" not in script
    assert "Experiment 5, a withdrawn run" in _read("docs/DETAILS.md")
    assert "live agents, the brief carried" not in _read("docs/CAVEATS.md")


def test_cc24c_replay_page_leads_with_7b_and_6b():
    page = _read("docs/replay.html")
    assert "One number:" not in page                            # cc24d: one label over three results was wrong
    lead = re.search(r"The result:</b> ([^<]*)", page).group(1)
    assert lead.startswith("With Aider on a free model and the rule reversed in another repository")
    assert "(Experiment 7b)" in lead and "(Experiment 6b)" in lead
    assert "Experiment 4" not in lead and "out of sync" not in lead
    assert lead.rstrip().endswith("(Experiment 6b). See"), "cc24d: no stray period before the links"
    assert "(Experiment 6b). (" not in page


def test_cc24c_details_bullets_describe_the_current_cut_and_name_results():
    details = _read("docs/DETAILS.md")
    assert not re.search(r"\*\*Row \d", details), "results are named, not numbered"
    assert "Rows 1 and 3" not in details and "Which README rows" not in details
    video = re.search(r"- \*\*The video\.\*\*(.*?)\n- \*\*", details, re.S).group(1)
    assert f"A {claims.DECK_SECONDS}-second cut in {claims.DECK_SCENES} scenes" in video
    assert "live BLOCK take" in video and "two-tool live clip" not in video and "re-cut" not in video
    # cc24d (refuter): the caveats heading covers what the README now carries, 6b included; nits 3 and 4
    assert "Caveats for the three README results" not in details and "caveats-for-the-three-readme-results" not in details
    caveats = details[details.index("### Caveats for the README's results and other headline numbers"):]
    caveats = caveats[:caveats.index("<!-- measured:end -->")]
    for item in ("**Experiment 7b, the lead.**", "**Experiment 6b, the limit.**", "**The Backstage catch"):
        assert item in caveats, item
    assert "- **Which results were registered.**" in details and "Which README results" not in details
    assert "The cut described above (the file precedent-demo.mp4, not in this repository) is the re-cut" in details


def test_cc24c_the_mcp_only_header_is_explained():
    script = _read("VIDEO_SCRIPT.md")
    assert "Tools: Precedent MCP server only (no shell, no file edits)" in script
    assert "OpenCode's own built-in Read and Grep stayed on, and it used them" in script


def test_cc24c_no_run_link_is_called_the_latest_when_it_is_run_1():
    for name, text in _public_text().items():
        for m in re.finditer(r"\[([^\]]*)\]\((https://github\.com/[^)]*/actions/runs/\d+)\)", text):
            label, url = m.group(1).lower(), m.group(2)
            if "latest" in label:
                assert url == claims.LIVE_DEMO_RUN2, (name, m.group(0))
        assert not re.search(r"latest public run\]\(" + re.escape(claims.LIVE_DEMO_RUN1), text), name
    # the workflow file keeps its cron; no document says the schedule was removed (cc24d: the workflow is disabled)
    for name, text in _public_text().items():
        assert not re.search(r"(cron|schedule)[^.]{0,40}\b(removed|deleted)\b", text, re.I), name
