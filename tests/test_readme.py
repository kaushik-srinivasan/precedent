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
    paragraphs and table rows wrap at WIDTH characters. Images are not counted."""
    n = 0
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
    assert len(text.splitlines()) <= 34
    a, b = text.index("<!-- measured:start -->"), text.index("<!-- measured:end -->")
    block = text[a:b]
    rows = [r for r in block.splitlines() if r.startswith("| ") and "Result" not in r]
    assert len(rows) == 4 and len(block.splitlines()) <= 9 and "{{" not in text
    # the headline row says which run of Experiment 5 it is: the one where the tool's own hook delivered the notice
    assert "second run, notice delivered by Claude Code's own prompt hook" in rows[0]
    assert re.search(r"\d+ of 15 after reading", rows[0])
    # the baseline stands beside the headline, in its one wording: against a complete, current rules file there is no gain
    assert "against a complete, up-to-date rules file:" in rows[1] and "in both arms (a tie)" in rows[1]
    assert "backstage/backstage/pull/34294" in rows[2] and "replay.html" in rows[2]
    # the lead is the claim a synced rules file cannot match, with its three pieces of evidence
    lead = text[:text.index("docs/precedent.gif")]
    for part in ("already mid-task", "pull requests already open", "/pull/6", "with no new commit",
                 "live two-tool recording", "recall.html"):
        assert part in lead, part
    # one link to every caveat, kept in DETAILS.md under "Honest limits"
    assert "docs/DETAILS.md#honest-limits" in block
    for part in ("docs/precedent.gif", "| Judging criterion |", "**Not just rules sync:**",
                 "**Award: Best use of shared memory.**", "**Meko owns the record:**",
                 "stored in Meko as a supersession record", "python -m demo.replay"):
        assert part in text, part
    details = (ROOT / "docs" / "DETAILS.md").read_text("utf-8")
    assert "### Caveats for the three README results" in details and "\n## Honest limits\n" in details
    limits = " ".join(details[details.index("\n## Honest limits\n"):details.index("\n## Licence")].split())
    for kept in ("caveats-for-the-three-readme-results", "one agent family", "SQLite", "pre-registered",
                 "one case found by search", "synthetic", "one real take", "recorded cases", "mostly a null"):
        assert kept in limits, f"a caveat cut from the README or the video is not under Honest limits: {kept}"
    assert "## Meko owns the supersession record" in details
