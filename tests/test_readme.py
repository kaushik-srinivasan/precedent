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
    # the order a newcomer reads: what it is, the one result, three steps to try it, their own repository, the picture,
    # then the real pull request
    marks = ["# Precedent", "**Precedent is ", "<!-- measured:start -->", "**The one result.**", "<!-- measured:end -->",
             "**Try it in three steps**", "\n1. ", "\n2. ", "\n3. ", "**60 seconds on your own repository**", "docs/precedent.gif",
             "<!-- numbers:start -->", "**On a real pull request.**", "<!-- numbers:end -->", "**Built on Meko"]
    at = [text.index(m) for m in marks]
    assert at == sorted(at), [m for m, x, y in zip(marks, at, at[1:]) if x > y]
    # what it is: two sentences, no number, no table above the picture
    what = blocks[1]
    assert what.startswith("**Precedent is ") and len(re.findall(r"[.!?](?:\*\*)?(?:\s|$)", visible(what))) == 2, what
    assert not re.search(r"\d", visible(what)) and "|" not in text[:text.index("docs/precedent.gif")]
    assert "already mid-task" in what and "pull requests that are already open" in what
    # the one result: ONE hook and ONE number, generated from bench/claims.py; the run it is from is named in the same
    # paragraph, and every other number is one link away
    from bench import claims, finalize
    a, b = text.index("<!-- measured:start -->"), text.index("<!-- measured:end -->")
    block = text[a:b]
    assert len(block.strip().splitlines()) == 2 and claims.plain_result() in block and claims.RUN2 in block
    assert claims.HOOK in block and "Experiment 5, pre-registered" in block and "docs/DETAILS.md#the-other-numbers" in block
    n = claims.N
    said = re.findall(r"\d+ of \d+", visible(block))
    assert said == [f"{n['rf']} of {n['rn']}", f"{n['rc']} of {n['rn']}"], said      # one comparison, nothing else
    assert "exploratory" not in block and "by pattern" not in block
    # no other result number on the first screen: the only "N of M" in the whole README is that comparison
    assert re.findall(r"\d+ of \d+", visible(text)) == said, "a second number is back on the README"
    assert not re.search(r"\d\d:\d\d UTC|\d+ full days|\d+ offline tests", text)
    assert "{{PLAIN_RESULT}}" in finalize.README_BLOCK and "{{PR6_URL}}" in finalize.README_MORE, "both blocks are generated"
    # three steps: the replay with no key, the offline minute, the live run on Meko
    steps = text[text.index("**Try it in three steps**"):text.index("docs/precedent.gif")]
    one, two, three = (steps[steps.index(f"\n{i}. "):].split("\n")[1] for i in (1, 2, 3))
    assert "replay.html" in one and "`precedent replay --case backstage`" in one and "no key" in one
    assert "`pip install -e .`" in two and "--offline" in two and "#try-it-in-one-minute-no-account" in two
    assert "Meko datapack" in three and "`python -m demo.live`" in three and "#run-it-on-meko-about-five-minutes" in three
    # their own repository: commands that exist (tests/test_own_repo.py runs them offline) and the Action
    own = text[text.index("**60 seconds on your own repository**"):text.index("docs/precedent.gif")]
    code = re.search(r"```bash\n(.*?)```", own, re.S).group(1).splitlines()
    assert len(code) == 5 and code[0].startswith("pip install -e .")
    for line, part in zip(code[1:], ("--offline bootstrap . --apply", "--offline learn --title", "--offline review --base",
                                     "--offline ledger export precedent-ledger.json")):
        assert line.startswith("precedent ") and part in line, line
    assert ".github/workflows/precedent-review.yml" in own and (ROOT / ".github" / "workflows" / "precedent-review.yml").exists()
    assert "#60-seconds-on-your-own-repository" in own
    details = (ROOT / "docs" / "DETAILS.md").read_text("utf-8")
    assert "\n## Try it in one minute (no account)\n" in details and "\n## Run it on Meko (about five minutes)\n" in details
    assert "\n## 60 seconds on your own repository\n" in details
    # below the picture: pull request #6 with its links and pull request #7; no times, no counts
    c, d = text.index("<!-- numbers:start -->"), text.index("<!-- numbers:end -->")
    more = text[c:d]
    p6 = claims.N["pr6"]
    for part in ("/pull/6)", "the same commit went from green to red after the rule changed on main", "with no new commit",
                 p6["run"], p6["checks"], "bench/results/pr6-evidence.json", claims.N["pr7"]["checks"], "bench/results/pr7-evidence.json"):
        assert part in more, part
    # every number that left the first screen is in DETAILS.md, generated, each with its label
    e, f = details.index("<!-- other:start -->"), details.index("<!-- other:end -->")
    other = details[e:f]
    assert "\n## The other numbers\n" in other and "{{" not in other
    for part in (claims.e5_sentence(2, capital=True), claims.plain_5b(), claims.e5b_sentence(), claims.baseline_file(),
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
    for kept in ("caveats-for-the-three-readme-results", "one agent family", "SQLite", "pre-registered",
                 "one case found by search", "synthetic", "one real take", "recorded cases", "mostly a null"):
        assert kept in limits, f"a caveat cut from the README or the video is not under Honest limits: {kept}"
    assert "## Meko owns the supersession record" in details
