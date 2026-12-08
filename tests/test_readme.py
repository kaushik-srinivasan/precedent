"""The README stays one screen: a structural check, since no browser is used to look at it."""
import math
import os
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
WIDTH = 110          # characters of text on one rendered line of a GitHub README
MOST = 35            # cc24b: +3 for what an independent review asked the first screen to say (7b registered before it
                     # ran and made the lead after its result; what the judges' self-learning and Backstage numbers are).
                     # rendered text lines above the closing row of links (25, plus the deviation note of 2026-12-06,
                     # which is said word for word, and the known limit on the limits line; one more since the note
                     # says that Experiment 6 was re-run as Experiment 6b and the limit carries 6b's counts). cc23: the
                     # note is one line linking docs/CAVEATS.md, and the lead box and the judges' box fit the same budget


def visible(md: str) -> str:
    md = re.sub(r"<!--.*?-->|<[^>]+>", "", md)
    md = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", md)
    return re.sub(r"[*`]", "", md)


def rendered_lines(markdown: str) -> int:
    """Text lines a reader sees: a heading or table row is at least one line, and
    paragraphs and table rows wrap at WIDTH characters. Images are not counted. Every line
    of a fenced code block is one line (GitHub scrolls a long one sideways), so a code line
    may not be longer than WIDTH."""
    n = 0
    fence = r"^```[^\n]*\n(.*?)^```[ ]*$"
    for body in re.findall(fence, markdown, re.S | re.M):
        rows = body.splitlines()
        assert all(len(r) <= WIDTH for r in rows), [r for r in rows if len(r) > WIDTH]
        n += len(rows)
    markdown = re.sub(fence, "", markdown, flags=re.S | re.M)
    for block in re.split(r"\n\s*\n", markdown.strip()):
        rows = [r for r in block.splitlines()
                if not re.fullmatch(r"\|[-| ]+\||<!--.*-->", r.strip())]
        if rows and all(r.lstrip().startswith("|") for r in rows):
            n += sum(max(1, math.ceil(len(visible(r).replace("|", " ").strip()) / WIDTH))
                     for r in rows)
        else:
            text = " ".join(visible(r).strip() for r in rows).strip()
            n += math.ceil(len(text) / WIDTH) if text else 0
    return n


def test_readme_is_one_screen_and_keeps_its_parts():
    text = (ROOT / "README.md").read_text("utf-8")
    blocks = text.strip().split("\n\n")
    links, above = blocks[-1], "\n\n".join(blocks[:-1])
    assert links.count("](") >= 5 and "docs/DETAILS.md" in links and "replay.html" in links
    assert rendered_lines(above) <= MOST, rendered_lines(above)
    assert len(text.splitlines()) <= 40 and "{{" not in text     # cc23: the lead box's four paragraphs, one blockquote
    # the first screen (cc24, the judges of cc23): THREE plain sentences (the problem, what Precedent does, the one number
    # with its limit in the same sentence and the same weight), ONE picture, then the judges' box. ONE lead everywhere:
    # Experiment 7b with its first run; Experiment 6b's rules file updated at once as prominent; the deviation paragraph
    # is in DETAILS.md, linked from the one line of limits
    from bench import claims, finalize
    marks = ["# Precedent", "<!-- measured:start -->", claims.FRONT_PROBLEM, "With Aider on a free model and the rule reversed in another repository",
             "<!-- measured:end -->", "docs/headline.svg", "<!-- numbers:start -->", "**For judges:**",
             "| Criterion (weight) | Open | The number |", "| Use of Meko (30%) |", "| Impact and usefulness (25%) |",
             "| Technical execution (20%) |", "| Innovation (15%) |", "| Presentation (10%) |", "**Try it, no key:**",
             "**Limits:**", "<!-- numbers:end -->", "**More ways to run it.**", "**Built on Meko"]
    at = [text.index(m) for m in marks]
    assert at == sorted(at), [m for m, x, y in zip(marks, at, at[1:]) if x > y]
    a, b = text.index("<!-- measured:start -->"), text.index("<!-- measured:end -->")
    front = text[a:b]
    assert front == "<!-- measured:start -->\n" + claims.front() + "\n", "python -m bench.finalize"
    assert text.index("<!-- measured:start -->") == text.index("\n\n") + 2, "the three sentences come right under the title"
    said = visible(claims.front())
    # cc24c: plain sentences, none nested: the problem, what Precedent does, the 7b result, its provenance, 6b.
    # cc24d (refuter): six, the provenance says why 7b became the lead, then the first run as its own sentence
    assert len(re.findall(r"[.!?](?=\s|$)", said)) == 6, "six plain sentences"
    assert not re.search(r"\d", claims.FRONT_PROBLEM + claims.FRONT_WHAT), "the problem and the product carry no number"
    assert "Meko](https://mekodata.ai)" in claims.FRONT_WHAT
    first = text[:text.index("<!-- numbers:start -->")]
    for word in ("supersed", "ledger", "datapack", "Datapack"):
        assert word not in visible(first), f"the first screen uses '{word}' without saying what it is"
    # lower down, the word's first use says what it is
    assert "datapack](docs/DETAILS.md#run-it-on-meko-about-five-minutes) (Meko's name for one team's store)" in text
    # ONE lead (cc24): Experiment 7b, said with its first run as the registration asks; Experiment 6b in the same
    # sentence, bold like the lead; nothing else measured on the first screen
    x, xb, k = claims.X7R, claims.X7B, claims.X6B
    number = claims.lead("front number")
    assert f"**{x['s']} of {x['n']}** tickets, and with Precedent in **{x['p']} of {x['n']}** (Experiment 7b" in number
    assert f"Its first run (Experiment 7's Aider part, not completed): {xb['s']} of {xb['n']} against {xb['p']} of {xb['n']}" in number
    assert f"**as well as Precedent: {k['s']} of {k['n']} against {k['p']} of {k['n']}** (Experiment 6b)" in number
    assert number.count("**") == 6, "the lead's two counts and the limit are bold alike"
    assert "8A" not in visible(first) and "Experiment 8" not in visible(first), "one lead on the first screen"
    assert visible(text).count("as well as Precedent") == 1, "the limit is said once on the README"
    assert "Precedent's edge is over" not in text and "no difference" not in text
    # ONE picture (cc17, cc24): the headline chart, drawn from bench/claims.py by bench/headline_chart.py. Experiment 7b
    # and its first run (the repository's own stale rules files against Precedent) and, as prominent, Experiment 6b (a
    # rules file updated at once against Precedent), all Aider on the same model
    assert len(re.findall(r"<img ", text)) == 1 and text.count("![") == 0, "one picture"
    from bench import headline_chart
    picture = ROOT / "docs" / "headline.svg"
    assert picture.is_file() and picture.read_text("utf-8") == headline_chart.svg(), "python -m bench.headline_chart"
    import xml.dom.minidom
    xml.dom.minidom.parseString(picture.read_text("utf-8"))
    svg = picture.read_text("utf-8")
    assert min(int(n) for n in re.findall(r'font-size="(\d+)"', svg)) >= 14 and 'viewBox="0 0 800 ' in svg
    labels = re.findall(r">(\d+ of \d+)<", svg)
    assert labels == [f"{x['s']} of {x['n']}", f"{x['p']} of {x['n']}", f"{xb['s']} of {xb['n']}", f"{xb['p']} of {xb['n']}",
                      f"{k['s']} of {k['n']}", f"{k['p']} of {k['n']}"], labels
    for part in ("Changes written to the old rule", "Aider", "in sync with each other but stale", "Precedent",
                 "written before the rule changed", "first run", "not completed", "Experiment 7b", "Experiment 6b",
                 "updated at once", "did as well as Precedent"):
        assert part in svg, part
    assert headline_chart.UPDATED in svg and headline_chart.STALE in svg and headline_chart.PREC in svg
    assert not claims.label_errors(svg)
    alt = re.search(r'<img src="docs/headline.svg" width="\d+" alt="([^"]+)"', text).group(1)
    for part in ("Bar chart", "Aider", "registered rerun", "in sync with each other but stale", "Precedent", "not completed",
                 "updated at once", "the same as Precedent"):
        assert part in alt, part
    assert not re.search(r"\d", alt), "the alt text spells its counts; the numbers on the page are the measured block's"
    assert not (ROOT / "demo" / "transcripts" / "two_tools_live.json").exists(), "the two-tool clip is withdrawn"
    # few hedge words on the first screen
    assert not re.search(r"\b(may|might|likely|somewhat|perhaps|roughly|arguably|probably|possibly)\b", visible(first), re.I)
    assert rendered_lines(first) <= 10, rendered_lines(first)
    (try_it,) = [b for b in blocks if b.startswith("**Try it, no key:**")]
    for part in ("`pip install -e .`", "`precedent replay --case backstage`", "replay.html", claims.QUOTA_NOTE):
        assert part in try_it, part
    assert try_it.count("`") == 4, "one command after the install"
    for gone in ("reaches only the next session", "cannot match", "Not just rules sync"):   # the control contradicts these
        assert gone not in text, gone
    assert finalize.README_BLOCK == "{{FRONT}}\n"
    for part in ("{{JUDGES_BOX}}", "{{QUOTA_NOTE}}", "{{README_LIMITS}}"):
        assert part in finalize.README_MORE, part
    # every "N of M" on the README: the lead and its first run, Experiment 6b, then the judges' box; nothing else
    want = [f"{x['s']} of {x['n']}", f"{x['p']} of {x['n']}", f"{xb['s']} of {xb['n']}", f"{xb['p']} of {xb['n']}",
            f"{k['s']} of {k['n']}", f"{k['p']} of {k['n']}", f"{claims.E8_V['r_meko']} of {claims.E8_V['r_hits']}"]
    assert re.findall(r"\d+ of \d+", visible(text)) == want, "another number is on the README"
    assert not re.search(r"\d\d:\d\d UTC|\d+ full days|\d+ offline tests|\d+ tests\b", text) and "by pattern" not in text
    assert "|" not in visible(text[:text.index("<!-- numbers:start -->")]), "no table on the first screen"
    # the judges' box (cc23): per criterion and weight, ONE link and ONE number, built from bench/claims.py
    c, d = text.index("<!-- numbers:start -->"), text.index("<!-- numbers:end -->")
    assert text[c:d].startswith("<!-- numbers:start -->\n" + claims.judges_box()), "the judges' box comes right under the picture"
    table = {r.split("|")[1].strip(): r for r in text[c:d].splitlines() if r.startswith("| ") and "%)" in r}
    assert list(table) == ["Use of Meko (30%)", "Impact and usefulness (25%)", "Technical execution (20%)",
                           "Innovation (15%)", "Presentation (10%)"]
    details = (ROOT / "docs" / "DETAILS.md").read_text("utf-8")
    for name, row in table.items():           # the criteria and weights are the ones DETAILS.md lists
        assert f"| {name} |" in details, name
        assert row.split("|")[2].count("](") == 1, f"one link: {name}"
        assert re.search(r"\d", row.split("|")[3]), f"one number: {name}"
    p6 = claims.N["pr6"]
    for name, part in (("Use of Meko (30%)", "docs/MEKO_USAGE.md"), ("Use of Meko (30%)", f"{claims.N['sl_low']} to {claims.N['sl_high']}"),
                       ("Impact and usefulness (25%)", "/pull/6)"), ("Impact and usefulness (25%)", f"red {p6['seconds']} seconds later"),
                       ("Impact and usefulness (25%)", "no new commit"), ("Technical execution (20%)", "backstage/backstage/pull/34294"),
                       ("Technical execution (20%)", "an offline replay of the review blocks it"), ("Innovation (15%)", "docs/ARCHITECTURE.md"),
                       ("Innovation (15%)", claims.lead("judges hits")), ("Innovation (15%)", "(Experiment 7b)"),
                       ("Presentation (10%)", "VIDEO_SCRIPT.md"),
                       ("Presentation (10%)", f"a {claims.DECK_SECONDS}-second cut in {claims.DECK_SCENES} scenes")):
        assert part in table[name], (name, part)
    # ONE line of limits: links only. The small samples (CAVEATS.md), every limit and the deviations from the registration
    # (DETAILS.md): the deviation paragraph left the README (cc24) and stays one click away
    (limits,) = [r for r in text.splitlines() if r.startswith("**Limits:**")]
    assert limits == finalize.README_LIMITS
    for part in ("docs/CAVEATS.md#small-samples-plainly", "docs/DETAILS.md#honest-limits",
                 "docs/DETAILS.md#deviations-from-the-registration", "Experiment 6 withdrawn, re-run as Experiment 6b"):
        assert part in limits, part
    assert "Deviation from preregistration" not in text and "withdrawn from the public release" not in text
    dev = details[details.index("\n## Deviations from the registration\n"):]
    dev = dev[:dev.index("\n## ", 5)]
    assert claims.DEVIATION in dev and claims.LEAD_REASON in dev and "CAVEATS.md" in dev and "PREREG.md" in dev
    assert "<!-- deviation:start -->" in details and finalize.DETAILS_DEVIATION.startswith("## Deviations from the registration")
    caveats = (ROOT / "docs" / "CAVEATS.md").read_text("utf-8")
    assert caveats == claims.caveats_md(), "python -m bench.finalize"
    for part in (claims.DEVIATION, claims.KNOWN_LIMIT, claims.E6B_PREREG, claims.SYNCED_FILE_DESIGN, claims.EDGE,
                 claims.E8B_STATUS, claims.e7_detail(), claims.plain_source(), "PREREG.md", "PREREG_ADDENDUM_2026-12-06.md",
                 "\n## Small samples, plainly\n", claims.lead("small samples"), claims.SMALL_SAMPLES_SAID, claims.LEAD_REASON):
        assert part in caveats, part
    assert not claims.audit(claims.plain(caveats))[1] and not claims.label_errors(caveats)
    assert text.count("#honest-limits") == 1 and "Limits: what a simple hook also does" not in text
    assert text.count("docs/DETAILS.md#works-with-a-shared-rules-repository-covers-what-it-cannot") <= 1
    assert "\n## Works with a shared rules repository; covers what it cannot\n" in details
    # how to try it: the replay with no key and no Meko call, the offline minute, the live run on Meko
    steps = try_it + " " + next(b for b in blocks if b.startswith("**More ways to run it.**"))
    for part in ("replay.html", "`precedent replay --case backstage`", "no key", "no Meko call", "`pip install -e .`",
                 "--offline", "#try-it-in-one-minute-no-account", "#60-seconds-on-your-own-repository", "Meko datapack",
                 "`python -m demo.live`", "#run-it-on-meko-about-five-minutes", "/actions/runs/"):
        assert part in steps, part       # tests/test_own_repo.py runs the own-repository section's commands offline
    assert (ROOT / ".github" / "workflows" / "precedent-review.yml").exists()
    assert "\n## Try it in one minute (no account)\n" in details and "\n## Run it on Meko (about five minutes)\n" in details
    assert "\n## 60 seconds on your own repository\n" in details and ".github/workflows/precedent-review.yml" in details
    # DETAILS.md opens the same way (a generated lead: Experiment 7b, 6b as prominent), then the two things on record
    e, f = details.index("<!-- lead:start -->"), details.index("<!-- lead:end -->")
    lead = details[e:f]
    assert f"**{claims.LEAD_CLAIM}**" in lead and "{{" not in lead
    assert lead.split("\n", 1)[1].startswith(claims.lead_box() + "\n\n**" + claims.LEAD_CLAIM), \
        "DETAILS opens on the lead box (Experiment 7b), then the claim; the deviation is under its own title"
    assert "Experiment 6 withdrawn" not in lead and "Deviation from preregistration" not in lead
    for part in ("CAVEATS.md", "/pull/6)", "self-learning", "#deviations-from-the-registration",
                 "collective memory", "#honest-limits", "the known limit Experiment 6b measured", "both runs of Aider"):
        assert part in lead, part
    heads = ["<!-- lead:start -->", "\n## What a synced rules file does not do\n",
             "\n## What the data shows Precedent on Meko adds\n", "\n## Limits: what a simple hook also does\n",
             "\n## What calls Meko and what does not\n"]
    at = [details.index(h) for h in heads]
    assert at == sorted(at), heads
    opening = details[at[1]:at[2]]
    for part in ("pull/6)", "pull/7/checks", "Aider", "**Then the drift number.**",
                 claims.plain_result(), "#limits-what-a-simple-hook-also-does", "Experiment 7b"):
        assert part in opening, part
    control = details[at[3]:at[4]]                 # the known limit, under its own title
    assert claims.KNOWN_LIMIT in control and "withdrawn control" in control and claims.SYNCED_FILE_DESIGN in control
    assert "<!-- e6b:start -->" in control and "Design arguments, not measured by Experiment 6b" in control
    assert "Said first" not in details and "said-first" not in details
    assert "#what-calls-meko-and-what-does-not" in text
    # every number that is not on the first screen is in DETAILS.md, generated, each with its label
    e, f = details.index("<!-- other:start -->"), details.index("<!-- other:end -->")
    other = details[e:f]
    assert "\n## The other numbers\n" in other and "{{" not in other
    for part in (claims.plain_result(), claims.plain_source(), claims.e5b_sentence(), claims.baseline_file(),
                 "backstage/backstage/pull/34294", f"{claims.N['days']} full days", claims.pr6_sentence(),
                 claims.e7_detail()):
        assert part in other, part
    assert "two-tools-block.jpg" not in text and not (ROOT / "docs" / "two-tools-block.jpg").exists()
    for part in ("aiming for the Best use of shared memory award", "**Meko owns the record:**",
                 "stored in Meko as a supersession record", "read back from Meko first",
                 "#meko-owns-the-supersession-record", "docs/MEKO_USAGE.md", "docs/ARCHITECTURE.md", "python -m demo.replay",
                 "whose checks decide a block is in Meko AMP Postgres (cluster `precedent-ledger`; SQLite in CI)",
                 "theme: Coding agents and ADLC"):
        assert part in text, part
    # the full limits are in DETAILS.md: every caveat, with the known limit and both Aider results
    assert "### Caveats for the README's results and other headline numbers" in details and "\n## Honest limits\n" in details
    assert "Impact and usefulness (25%)" in details
    limits = " ".join(details[details.index("\n## Honest limits\n"):details.index("\n## Licence")].split())
    for kept in ("caveats-for-the-readmes-results-and-other-headline-numbers", "one small exploratory run", "did as well for sessions in flight", "SQLite", "pre-registered",
                 "one case found by search", "synthetic", "re-cut", "recorded cases", "mostly a null",
                 claims.KNOWN_LIMIT, "its first run did not show the effect", "three ways at once",
                 f"{xb['s']} of {xb['n']} against {xb['p']} of {xb['n']}", "confounded with run order", "Experiment 7b",
                 "resolved from the ledger's fallback", "closed early"):
        assert kept in limits, f"a caveat cut from the README or the video is not under Honest limits: {kept}"
    assert "## Meko owns the supersession record" in details


def test_the_meko_diagram_is_well_formed_names_every_part_and_is_linked():
    import xml.etree.ElementTree as ET
    svg = ROOT / "docs" / "meko-brain.svg"
    root = ET.parse(svg).getroot()
    assert root.tag.endswith("svg") and root.get("viewBox") == "0 0 1200 790"
    said = " ".join(e.text or "" for e in root.iter() if e.tag.endswith(("text", "title", "desc")))
    for part in ("Meko is the brain", "Knowledge base", "Memory", "Collective memory", "Conversations, decision traces",
                 "Artifacts", "Self-learning", "Postgres in the datapack", "Projects and datapacks", "Two accounts",
                 "brief", "review", "recall", "explain", "appeals", "write-back", "receipt", "Prompt hook", "Aider",
                 "precedent-mcp", "no Meko call"):
        assert part in said, part
    usage = (ROOT / "docs" / "MEKO_USAGE.md").read_text("utf-8")
    for tool in re.findall(r"\b(?:knowledgebase|memory|conversation|artifact|selflearning|project|datapack|context)_[a-z_]+\b", said):
        assert tool in usage, f"the diagram names a Meko tool the usage table does not: {tool}"
    assert all(len(e.text or "") <= 42 for e in root.iter() if e.get("class") in ("b", "r", "w", "n", "m")), "a card line is too long"
    for doc in ("README.md", "docs/DETAILS.md", "docs/ARCHITECTURE.md"):
        assert "meko-brain.svg" in (ROOT / doc).read_text("utf-8"), doc


HOOK_FILES = ("README.md", "VIDEO_SCRIPT.md")


def test_the_live_block_take_is_said_plainly_once_recorded():
    """cc24: the live BLOCK take is recorded (scene 4 of the video): a fresh agent without the brief wrote the old rule and
    the review in strict mode blocked it, citing S02 from Meko, for one Meko conversation turn. The README, the video
    script and the sheet say it in bench/claims.py's one sentence, as visible text (not in a comment), and no TODO-L2
    placeholder is left in them."""
    from bench import claims
    assert "S02" in claims.LIVE_TAKE and "one Meko conversation turn" in claims.LIVE_TAKE and "--strict" in claims.LIVE_TAKE
    files = {name: (ROOT / name).read_text("utf-8") for name in HOOK_FILES}
    sheet = ROOT.parent / "SUBMISSION.md"
    if sheet.exists():
        files["SUBMISSION.md"] = sheet.read_text("utf-8")
    for name, text in files.items():
        shown = re.sub(r"<!--.*?-->", "", text, flags=re.S)
        assert claims.LIVE_TAKE in shown, f"{name}: the live take is not said in the one sentence"
        assert claims.TODO_L2 not in text, f"{name}: a TODO-L2 placeholder is left"


@pytest.mark.skipif(os.environ.get("PRECEDENT_RELEASE") != "1", reason="the release check runs with PRECEDENT_RELEASE=1")
def test_release_has_no_todo_left():
    """Before a push that ships the cut: every TODO-L2 hook has been filled (or removed)."""
    for name in HOOK_FILES:
        assert "TODO-L2" not in (ROOT / name).read_text("utf-8"), name
    sheet = ROOT.parent / "SUBMISSION.md"
    if sheet.exists():
        assert "TODO-L2" not in sheet.read_text("utf-8"), "SUBMISSION.md"
