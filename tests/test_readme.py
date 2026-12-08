"""The README stays one screen: a structural check, since no browser is used to look at it."""
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WIDTH = 110          # characters of text on one rendered line of a GitHub README
MOST = 32            # rendered text lines above the closing row of links (25, plus the deviation note of 2026-12-06,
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
    # the order a newcomer reads (cc16, a product page): ONE plain sentence saying what it is and for whom, ONE picture
    # (the cross-vendor block, a frame of the live two-tool recording) with a one-line caption, the cross-repository
    # result for both tools as measured, ONE command to try with no key; then ONE line of limits, the per-criterion
    # table whose rows carry the evidence on record, where it stands next to a shared rules repository, the other ways
    # to run it, what Meko does
    marks = ["# Precedent", "**Precedent is a shared memory of team decisions for teams that run coding agents", "docs/headline.svg", "<!-- measured:start -->",
             "> **Rules files not updated with the reversal:", "> **A rules file updated at once:", "> Precedent's edge is over",
             "> Beside it, as registered:", "<!-- measured:end -->", "**Try it, no key:**", "<!-- numbers:start -->",
             "**[Limits](docs/DETAILS.md#honest-limits):**", "**For judges:**", "| Criterion (weight) | Open | The number |",
             "| Use of Meko (30%) |", "| Impact and usefulness (25%) |", "| Technical execution (20%) |", "| Innovation (15%) |",
             "| Presentation (10%) |", "<!-- numbers:end -->", "**More ways to run it.**", "**Built on Meko"]
    at = [text.index(m) for m in marks]
    assert at == sorted(at), [m for m, x, y in zip(marks, at, at[1:]) if x > y]
    from bench import claims, finalize
    # the opener: what it is and for whom, for a reader who has never heard of it. One sentence, no number, and none
    # of the project's own words ("supersede", "ledger", "datapack") without a gloss; then who it is built on
    what = blocks[1]
    assert what == f"**{claims.OPENER}** Built on [Meko](https://mekodata.ai)."
    assert claims.OPENER.startswith("Precedent is a shared memory of team decisions for teams that run coding agents") and claims.OPENER.count(".") == 1
    assert not re.search(r"\d", claims.OPENER) and len(visible(what)) <= 2 * WIDTH
    first = text[:text.index("<!-- numbers:start -->")]
    for word in ("supersed", "ledger", "datapack", "Datapack"):
        assert word not in visible(first), f"the first screen uses '{word}' without saying what it is"
    # lower down, the word's first use says what it is
    assert "datapack](docs/DETAILS.md#run-it-on-meko-about-five-minutes) (Meko's name for one team's store)" in text
    # ONE picture (cc17): the headline chart, drawn from bench/claims.py by bench/headline_chart.py. Experiment 7b and
    # its first run, the repository's own stale rules files against Precedent; its design and the first run's status are
    # said in the chart's own caption, so the README needs no caption line under it
    assert len(re.findall(r"<img ", text)) == 1 and text.count("![") == 0, "one picture"
    from bench import headline_chart
    picture = ROOT / "docs" / "headline.svg"
    assert picture.is_file() and picture.read_text("utf-8") == headline_chart.svg(), "python -m bench.headline_chart"
    import xml.dom.minidom
    xml.dom.minidom.parseString(picture.read_text("utf-8"))
    svg = picture.read_text("utf-8")
    assert min(int(n) for n in re.findall(r'font-size="(\d+)"', svg)) >= 14 and 'viewBox="0 0 800 ' in svg
    labels = re.findall(r">(\d+ of \d+)<", svg)
    assert labels == [f"{claims.X7R['s']} of {claims.X7R['n']}", f"{claims.X7R['p']} of {claims.X7R['n']}",
                      f"{claims.X7B['s']} of {claims.X7B['n']}", f"{claims.X7B['p']} of {claims.X7B['n']}"], labels
    for part in ("Changes written to the old rule", "Aider", "in sync with each other but stale", "plus Precedent",
                 "written before the rule changed", "first run", "not completed", "Experiment 7b"):
        assert part in svg, part
    assert not claims.label_errors(svg)
    alt = re.search(r'<img src="docs/headline.svg" width="\d+" alt="([^"]+)"', text).group(1)
    for part in ("Bar chart", "Aider", "registered rerun", "in sync with each other but stale", "Precedent", "not completed"):
        assert part in alt, part
    assert not re.search(r"\d", alt), "the alt text spells its counts; the numbers on the page are the measured block's"
    assert blocks[3].startswith("<!-- measured:start -->"), "no caption line: the chart carries its own"
    assert not (ROOT / "demo" / "transcripts" / "two_tools_live.json").exists(), "the two-tool clip is withdrawn"
    # few hedge words on the first screen
    assert not re.search(r"\b(may|might|likely|somewhat|perhaps|roughly|arguably|probably|possibly)\b", visible(first), re.I)
    # the first screen is the opener, the picture with its caption, the measured result and one command: few lines of text
    # 11 since Experiment 8A (2026-12-06): the measured block also says 8A, 8B's status and the edge, precisely; the
    # limits line and the "Already sync" line gave the lines back, so the whole page keeps its budget (MOST). 12 since
    # cc23: the lead box gives Experiment 6b a line of its own, as prominent as 8A's
    assert rendered_lines(first) <= 12, rendered_lines(first)
    (try_it,) = [b for b in blocks if b.startswith("**Try it, no key:**")]
    for part in ("`pip install -e .`", "`precedent replay --case backstage`", "replay.html"):
        assert part in try_it, part
    assert len(visible(try_it)) <= WIDTH and try_it.count("`") == 4, "one command after the install"
    for gone in ("reaches only the next session", "cannot match", "Not just rules sync"):   # the control contradicts these
        assert gone not in text, gone
    # the measured block (cc23), generated from bench/claims.py: the lead box. ONE sentence with ONE number (Experiment
    # 8A); in the same box, as prominent, Experiment 6b's file updated at once; the edge sentence word for word; then, as
    # the addendum asks wherever Experiment 8 is quoted, 7b and Experiment 7's first run beside it, and 8B's status
    a, b = text.index("<!-- measured:start -->"), text.index("<!-- measured:end -->")
    block = text[a:b]
    assert block == "<!-- measured:start -->\n" + claims.lead_box() + "\n"
    paras = claims.lead_box().split("\n>\n")
    assert len(paras) == 4 and paras[0] == "> " + claims.lead("lead 8a") and paras[1] == "> " + claims.lead("lead 6b")
    assert paras[0].count("**") == paras[1].count("**") == 2, "8A and 6b are equally prominent"
    assert paras[2] == "> " + claims.EDGE and paras[3].startswith("> Beside it, as registered: Experiment 7b")
    assert "Experiment 8B paused under the stop rule" in paras[3] and "pooled" not in visible(block)
    x, xb, k, e8 = claims.X7R, claims.X7B, claims.X6B, claims.X8
    assert f"{e8['s']} of {e8['n']} tickets shipped the old rule; with Precedent, {e8['p']} of {e8['n']}" in paras[0]
    assert f"{k['s']} of {k['n']} sessions shipped the old rule; with Precedent, {k['p']} of {k['n']} (no difference)" in paras[1]
    assert f"Experiment 7b, {x['s']} of {x['n']} against {x['p']} of {x['n']}" in paras[3]
    assert f"first Aider run, not completed, {xb['s']} of {xb['n']} against {xb['p']} of {xb['n']}" in paras[3]
    assert finalize.README_BLOCK == "{{LEAD_BOX}}\n" and "{{LIMITS_LINE}}" in finalize.README_MORE
    assert "{{JUDGES_BOX}}" in finalize.README_MORE
    # every "N of M" on the README: 8A, 6b, the edge, what stands beside it, then the judges' box; nothing else
    want = [f"{e8['s']} of {e8['n']}", f"{e8['p']} of {e8['n']}", f"{k['s']} of {k['n']}", f"{k['p']} of {k['n']}",
            f"{k['s']} of {k['n']}", f"{k['p']} of {k['n']}", f"{k['u']} of {k['n']}",
            f"{x['s']} of {x['n']}", f"{x['p']} of {x['n']}", f"{xb['s']} of {xb['n']}", f"{xb['p']} of {xb['n']}",
            f"{claims.E8_V['meko']} of {claims.E8_V['hits']}"]
    assert re.findall(r"\d+ of \d+", visible(text)) == want, "another number is on the README"
    assert not re.search(r"\d\d:\d\d UTC|\d+ full days|\d+ offline tests|\d+ tests\b", text) and "by pattern" not in text
    assert "|" not in visible(text[:text.index("<!-- numbers:start -->")]), "no table on the first screen"
    # the judges' box (cc23): per criterion and weight, ONE link and ONE number, built from bench/claims.py
    c, d = text.index("<!-- numbers:start -->"), text.index("<!-- numbers:end -->")
    assert claims.judges_box() in text[c:d]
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
                       ("Technical execution (20%)", "blocked"), ("Innovation (15%)", "docs/ARCHITECTURE.md"),
                       ("Innovation (15%)", claims.lead("judges hits")), ("Presentation (10%)", "VIDEO_SCRIPT.md"),
                       ("Presentation (10%)", f"a {claims.DECK_SECONDS}-second cut in {claims.DECK_SCENES} scenes")):
        assert part in table[name], (name, part)
    assert not (ROOT / "demo" / "transcripts" / "two_tools_live.json").exists(), "the two-tool clip is withdrawn"
    # ONE line of limits, linking the section that holds every limit; Experiment 6b's counts are in the measured block
    (limits,) = [r for r in text.splitlines() if r.startswith("**[Limits](")]
    assert limits == f"**[Limits](docs/DETAILS.md#honest-limits):** {claims.LIMITS_LINE}; {claims.README_LIMIT}"
    assert len(visible(limits)) <= WIDTH, "the limits are one line on the front page; the section says the rest"
    assert "a rules file updated at once did as well as Precedent" in limits
    # the deviation: ONE line (cc23) before the closing row of links; the full note and every caveat in docs/CAVEATS.md
    (note,) = [b for b in blocks if b.startswith("Experiment 6 withdrawn; re-run as Experiment 6b")]
    assert note == claims.DEVIATION_LINE.format(path="docs/CAVEATS.md") and blocks.index(note) == len(blocks) - 2
    assert note.startswith(claims.DEVIATION_6B[:-1] + " — details in [docs/CAVEATS.md](docs/CAVEATS.md)")
    assert "Deviation from preregistration" not in text, "the full note is in docs/CAVEATS.md"
    caveats = (ROOT / "docs" / "CAVEATS.md").read_text("utf-8")
    assert caveats == claims.caveats_md(), "python -m bench.finalize"
    for part in (claims.DEVIATION, claims.KNOWN_LIMIT, claims.E6B_PREREG, claims.SYNCED_FILE_DESIGN, claims.EDGE,
                 claims.E8B_STATUS, claims.e7_detail(), claims.plain_source(), "PREREG.md", "PREREG_ADDENDUM_2026-12-06.md"):
        assert part in caveats, part
    assert not claims.audit(claims.plain(caveats))[1] and not claims.label_errors(caveats)
    assert text.count("#honest-limits") == 1 and "Limits: what a simple hook also does" not in text
    # next to a shared rules repository: cc23's lead box carries the edge sentence verbatim (plain), so the README no
    # longer links that section; it is reached from DETAILS (the beside table and the Experiment 8 summary) and METRICS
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
    # DETAILS.md opens the same way (a generated lead), then the two things on record, then the limits
    e, f = details.index("<!-- lead:start -->"), details.index("<!-- lead:end -->")
    lead = details[e:f]
    assert f"**{claims.LEAD_CLAIM}**" in lead and "{{" not in lead
    assert lead.split("\n", 1)[1].startswith(claims.lead_box() + "\n\n" + claims.DEVIATION_LINE.format(path="CAVEATS.md")), \
        "DETAILS opens on the README's lead box, then the one deviation line"
    for part in ("CAVEATS.md", "/pull/6)", "self-learning",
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
    for part in ("award: best use of shared memory", "**Meko owns the record:**",
                 "stored in Meko as a supersession record", "read back from Meko first",
                 "#meko-owns-the-supersession-record", "docs/MEKO_USAGE.md", "docs/ARCHITECTURE.md", "python -m demo.replay",
                 "whose checks decide a block is in the datapack's own Postgres (SQLite in CI)",
                 "theme: Coding agents and ADLC"):
        assert part in text, part
    # the full limits are in DETAILS.md: every caveat, with the known limit and both Aider results
    assert "### Caveats for the three README results" in details and "\n## Honest limits\n" in details
    assert "Impact and usefulness (25%)" in details
    limits = " ".join(details[details.index("\n## Honest limits\n"):details.index("\n## Licence")].split())
    for kept in ("caveats-for-the-three-readme-results", "one small exploratory run", "did as well for sessions in flight", "SQLite", "pre-registered",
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
