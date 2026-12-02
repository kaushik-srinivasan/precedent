"""The README stays one screen: a structural check, since no browser is used to look at it."""
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WIDTH = 110          # characters of text on one rendered line of a GitHub README
MOST = 25            # rendered text lines above the closing row of links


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
    assert len(text.splitlines()) <= 34 and "{{" not in text
    # the order a newcomer reads: what it is, the two things a synced rules file does not do (an open pull request
    # that turned red with no new commit, a block across two vendors' tools), the one number, one line linking the
    # limits (what a simple hook also does), what else it adds, three steps to try it, the picture
    marks = ["# Precedent", "**Precedent is ", "<!-- measured:start -->", "**Two things a synced rules file does not do.**",
             "\n1. **A green pull request turned red with no new commit.**", "\n2. **A block across two vendors' tools.**",
             "**The one number.**", "[Limits: what a simple hook also does]", "<!-- measured:end -->", "**What else it adds**",
             "**Try it in three steps**", "\n1. **Nothing to install", "\n2. **One minute", "\n3. **Live on Meko",
             "docs/precedent.gif", "**Built on Meko"]
    at = [text.index(m) for m in marks]
    assert at == sorted(at), [m for m, x, y in zip(marks, at, at[1:]) if x > y]
    # what it is: two sentences, no number, no table above the picture
    what = blocks[1]
    assert what.startswith("**Precedent is ") and len(re.findall(r"[.!?](?:\*\*)?(?:\s|$)", visible(what))) == 2, what
    assert not re.search(r"\d", visible(what)) and "|" not in text[:text.index("docs/precedent.gif")]
    assert "whichever tool it runs in" in what and "pull requests that are already open" in what
    # the first block, generated from bench/claims.py: two things on record with no count, then ONE number
    # (Experiment 4, second pass), then the control in one line under its own title (Experiment 6: a hook re-reading
    # a synced rules file matched the recall), linked to the section that states it in full
    from bench import claims, finalize
    a, b = text.index("<!-- measured:start -->"), text.index("<!-- measured:end -->")
    block = text[a:b]
    title, pr, vendors, result, limits = [x for x in block.strip().splitlines()[1:] if x.strip()]
    assert title == "**Two things a synced rules file does not do.**"
    p6 = claims.N["pr6"]
    for part in ("/pull/6)", "the same commit went from green to red after the rule changed on main", p6["run"], p6["checks"],
                 "bench/results/pr6-evidence.json", "Red check runs", claims.N["pr7"]["checks"], "bench/results/pr7-evidence.json"):
        assert part in pr, part
    for part in ("Aider and Claude Code on one Meko memory", "the file Aider wrote, untouched, is blocked",
                 "demo/transcripts/two_tools_live.json", "Experiment 5b", "exploratory"):
        assert part in vendors, part
    assert (ROOT / "demo" / "transcripts" / "two_tools_live.json").is_file()
    assert not re.search(r"\d+ of \d+", visible(pr + vendors)), "the two things carry no count: the one number comes after"
    assert result.startswith("**The one number.**") and claims.HOOK in result and claims.plain_result() in result
    assert "Experiment 4, pre-registered, second pass" in result and "docs/DETAILS.md#the-other-numbers" in result
    assert limits.startswith("[Limits: what a simple hook also does](docs/DETAILS.md#limits-what-a-simple-hook-also-does)")
    assert claims.control_sentence() in limits and "Experiment 6" in limits and "our own control" in limits
    assert len(visible(limits)) <= 2 * WIDTH, "the limits are one short line on the front page; the section says the rest"
    n = claims.N
    assert n["kc"] == n["rc"], "'does this too' is said only while the control equals the recall"
    control = [f"{n['kc']} of {n['kn']}"]
    one = [f"{n['c']} of {n['cn']}", f"{n['cp']} of {n['cpn']}"]
    assert re.findall(r"\d+ of \d+", visible(result)) == one and re.findall(r"\d+ of \d+", visible(limits)) == control
    assert "by pattern" not in block
    # no other result number on the first screen: the one comparison and the control's count, nothing else
    assert re.findall(r"\d+ of \d+", visible(text)) == one + control, "another number is back on the README"
    assert not re.search(r"\d\d:\d\d UTC|\d+ full days|\d+ offline tests", text)
    assert "{{PLAIN_RESULT}}" in finalize.README_BLOCK and "{{CONTROL}}" in finalize.README_BLOCK and "{{PR6_URL}}" in finalize.README_BLOCK
    assert "<!-- numbers:start -->" not in text and "**Said first.**" not in text
    # what else it adds: named, no number, one link to the evidence
    adds = text[text.index("**What else it adds**"):text.index("**Try it in three steps**")]
    assert "#what-the-data-shows-precedent-on-meko-adds" in adds and not re.search(r"\d", visible(adds))
    for part in ("no hook written per tool", "which sessions were told", "trace", "a person's approval"):
        assert part in adds, part
    # three steps: the replay with no key and no Meko call, the offline minute, the live run on Meko
    steps = text[text.index("**Try it in three steps**"):text.index("docs/precedent.gif")]
    one, two, three = (steps[steps.index(f"\n{i}. "):].split("\n")[1] for i in (1, 2, 3))
    assert "replay.html" in one and "`precedent replay --case backstage`" in one and "no key" in one and "no Meko call" in one
    assert "`pip install -e .`" in two and "--offline" in two and "#try-it-in-one-minute-no-account" in two
    assert "#60-seconds-on-your-own-repository" in two      # tests/test_own_repo.py runs that section's commands offline
    assert "Meko datapack" in three and "`python -m demo.live`" in three and "#run-it-on-meko-about-five-minutes" in three
    assert "/actions/runs/" in three
    assert (ROOT / ".github" / "workflows" / "precedent-review.yml").exists()
    details = (ROOT / "docs" / "DETAILS.md").read_text("utf-8")
    assert "\n## Try it in one minute (no account)\n" in details and "\n## Run it on Meko (about five minutes)\n" in details
    assert "\n## 60 seconds on your own repository\n" in details and ".github/workflows/precedent-review.yml" in details
    heads = ["\n## Two things a synced rules file does not do\n", "\n## What the data shows Precedent on Meko adds\n",
             "\n## Limits: what a simple hook also does\n", "\n## What calls Meko and what does not\n"]
    at = [details.index(h) for h in heads]         # DETAILS.md opens the same way: the two things, then the limits
    assert at == sorted(at), heads
    opening = details[at[0]:at[1]]
    for part in ("pull/6)", "pull/7/checks", "Aider", "Claude Code", "two_tools_live.json", "**Then the one number.**",
                 claims.plain_result(), "#limits-what-a-simple-hook-also-does", "Experiment 7"):
        assert part in opening, part
    control = details[at[2]:at[3]]                 # the control is stated as plainly as before, under its own title
    assert claims.control_sentence() in control and "is enough" in control and "Experiment 6" in control
    assert "Said first" not in details and "said-first" not in details
    assert "#what-calls-meko-and-what-does-not" in text
    # every number that left the first screen is in DETAILS.md, generated, each with its label
    e, f = details.index("<!-- other:start -->"), details.index("<!-- other:end -->")
    other = details[e:f]
    assert "\n## The other numbers\n" in other and "{{" not in other
    for part in (claims.plain_result(), claims.plain_source(), claims.control_sentence(capital=True), claims.shipped_sentence(),
                 claims.e5_sentence(2, capital=True), claims.plain_5b(), claims.e5b_sentence(), claims.baseline_file(),
                 "backstage/backstage/pull/34294", f"{claims.N['days']} full days", claims.pr6_sentence()):
        assert part in other, part
    for part in ("docs/precedent.gif", "award: best use of shared memory", "**Meko owns the record:**",
                 "stored in Meko as a supersession record", "docs/MEKO_USAGE.md", "docs/ARCHITECTURE.md", "python -m demo.replay",
                 "whose checks decide a block is in the datapack's own Postgres (SQLite in CI)",
                 "theme: Coding agents and ADLC"):
        assert part in text, part
    # what left the README is in DETAILS.md: the tables, the criteria, every caveat
    assert "### Caveats for the three README results" in details and "\n## Honest limits\n" in details
    assert "| Judging criterion |" not in text and "Impact and usefulness (25%)" in details
    limits = " ".join(details[details.index("\n## Honest limits\n"):details.index("\n## Licence")].split())
    for kept in ("caveats-for-the-three-readme-results", "one agent family", "does as well for sessions in flight", "SQLite", "pre-registered",
                 "one case found by search", "synthetic", "one real take", "recorded cases", "mostly a null"):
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
                 "brief", "review", "recall", "explain", "appeals", "write-back", "receipt", "Claude Code", "Aider",
                 "precedent-mcp", "no Meko call"):
        assert part in said, part
    usage = (ROOT / "docs" / "MEKO_USAGE.md").read_text("utf-8")
    for tool in re.findall(r"\b(?:knowledgebase|memory|conversation|artifact|selflearning|project|datapack|context)_[a-z_]+\b", said):
        assert tool in usage, f"the diagram names a Meko tool the usage table does not: {tool}"
    assert all(len(e.text or "") <= 42 for e in root.iter() if e.get("class") in ("b", "r", "w", "n", "m")), "a card line is too long"
    for doc in ("README.md", "docs/DETAILS.md", "docs/ARCHITECTURE.md"):
        assert "meko-brain.svg" in (ROOT / doc).read_text("utf-8"), doc
