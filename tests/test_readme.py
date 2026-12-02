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
    assert len(text.splitlines()) <= 34 and "{{" not in text
    # the order a newcomer reads: what it is, the one result, three steps to try it, the picture, then the numbers
    marks = ["# Precedent", "**Precedent is ", "<!-- measured:start -->", "**The one result.**", "<!-- measured:end -->",
             "**Try it in three steps**", "\n1. ", "\n2. ", "\n3. ", "docs/precedent.gif", "<!-- numbers:start -->",
             "**On a real pull request.**", "**The numbers, with their labels.**", "<!-- numbers:end -->", "**Built on Meko"]
    at = [text.index(m) for m in marks]
    assert at == sorted(at), [m for m, x, y in zip(marks, at, at[1:]) if x > y]
    # what it is: two sentences, no number, no table above the picture
    what = blocks[1]
    assert what.startswith("**Precedent is ") and len(re.findall(r"[.!?](?:\*\*)?(?:\s|$)", visible(what))) == 2, what
    assert not re.search(r"\d", visible(what)) and "|" not in text[:text.index("docs/precedent.gif")]
    assert "already mid-task" in what and "pull requests that are already open" in what
    # the one result, in plain words, generated from bench/claims.py; the run it is from is named in the same paragraph
    from bench import claims, finalize
    a, b = text.index("<!-- measured:start -->"), text.index("<!-- measured:end -->")
    block = text[a:b]
    assert len(block.strip().splitlines()) == 2 and claims.plain_result() in block and claims.RUN2 in block
    assert "Experiment 5, pre-registered" in block and "docs/DETAILS.md#honest-limits" in block
    assert "An exploratory repeat with a second vendor's agent" in block
    assert "{{PLAIN_RESULT}}" in finalize.README_BLOCK and "{{PR6}}" in finalize.README_MORE, "both blocks are generated"
    # three steps: the replay with no key, the offline minute, the live run on Meko
    steps = text[text.index("**Try it in three steps**"):text.index("docs/precedent.gif")]
    one, two, three = (steps[steps.index(f"\n{i}. "):].split("\n")[1] for i in (1, 2, 3))
    assert "replay.html" in one and "`precedent replay --case backstage`" in one and "no key" in one
    assert "`pip install -e .`" in two and "--offline" in two and "#try-it-in-one-minute-no-account" in two
    assert "Meko datapack" in three and "`python -m demo.live`" in three and "#run-it-on-meko-about-five-minutes" in three
    details = (ROOT / "docs" / "DETAILS.md").read_text("utf-8")
    assert "\n## Try it in one minute (no account)\n" in details and "\n## Run it on Meko (about five minutes)\n" in details
    # the numbers below the picture: pull request #6 with its two links, then the labelled numbers
    c, d = text.index("<!-- numbers:start -->"), text.index("<!-- numbers:end -->")
    more = text[c:d]
    p6 = claims.N["pr6"]
    for part in ("/pull/6)", claims.pr6_sentence(), "with no new commit", p6["run"], p6["checks"], "bench/results/pr6-evidence.json",
                 claims.e5_sentence(2, capital=True), claims.e5b_sentence(), claims.baseline_file(),
                 "backstage/backstage/pull/34294", "docs/DETAILS.md"):
        assert part in more, part
    for part in ("docs/precedent.gif", "award: best use of shared memory", "**Meko owns the record:**",
                 "stored in Meko as a supersession record", "docs/MEKO_USAGE.md", "docs/ARCHITECTURE.md", "python -m demo.replay"):
        assert part in text, part
    # what left the README is in DETAILS.md: the tables, the criteria, every caveat
    assert "### Caveats for the three README results" in details and "\n## Honest limits\n" in details
    assert "| Judging criterion |" not in text and "Impact and usefulness (25%)" in details
    limits = " ".join(details[details.index("\n## Honest limits\n"):details.index("\n## Licence")].split())
    for kept in ("caveats-for-the-three-readme-results", "one agent family", "SQLite", "pre-registered",
                 "one case found by search", "synthetic", "one real take", "recorded cases", "mostly a null"):
        assert kept in limits, f"a caveat cut from the README or the video is not under Honest limits: {kept}"
    assert "## Meko owns the supersession record" in details
