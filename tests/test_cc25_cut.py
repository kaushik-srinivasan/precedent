"""cc25: the cut's length and scene count are said the same way everywhere.

bench/claims.py reads them from the deck (docs/presentation.json: `video_seconds`, one `slides` page per scene) and
writes them as JUDGES_DECK, "a {seconds}-second cut in {scenes} scenes". The README's judges' box, the DETAILS video
bullet, the video script's length line and the submission sheet beside the repository must all say exactly that, and
none of them may say another cut length or scene count. The deck is ONE deck: the pitch pages, then the scenes.
"""
import json
import re
from pathlib import Path

from bench import claims

ROOT = Path(__file__).resolve().parent.parent
SHEET = ROOT.parent / "SUBMISSION.md"      # kept beside the repository, not in it
DECK = json.loads((ROOT / "docs" / "presentation.json").read_text("utf-8"))
CUT = claims.JUDGES_DECK.format(seconds=claims.DECK_SECONDS, scenes=claims.DECK_SCENES)
CUT_RX = re.compile(r"\b(\d+)-second cut in (\d+) scenes\b", re.I)


def _texts():
    t = {"README.md": (ROOT / "README.md").read_text("utf-8"), "docs/DETAILS.md": (ROOT / "docs" / "DETAILS.md").read_text("utf-8"),
         "VIDEO_SCRIPT.md": (ROOT / "VIDEO_SCRIPT.md").read_text("utf-8")}
    if SHEET.exists():
        t["SUBMISSION.md"] = SHEET.read_text("utf-8")
    return t


def test_the_deck_is_the_cut():
    slides = DECK["slides"]
    assert claims.DECK_SECONDS == round(DECK["video_seconds"]) and claims.DECK_SCENES == len(slides) == 12
    assert slides[0]["video_seconds"][0] == 0
    for a, b in zip(slides, slides[1:]):
        assert abs(a["video_seconds"][1] - b["video_seconds"][0]) < 0.05, (a["scene"], b["scene"])
    assert abs(slides[-1]["video_seconds"][1] - DECK["video_seconds"]) < 0.05
    assert len(DECK["pitch"]) == 9 and DECK["pages"] == len(DECK["pitch"]) + len(slides)


def test_every_surface_says_the_same_cut():
    capital = CUT[0].upper() + CUT[1:]
    texts = _texts()
    judges = [ln for ln in texts["README.md"].splitlines() if ln.startswith("| Presentation (10%) |")]
    assert len(judges) == 1 and judges[0].rstrip().endswith(f"| {CUT} |"), judges
    video = re.search(r"- \*\*The video\.\*\*(.*?)\n- \*\*", texts["docs/DETAILS.md"], re.S).group(1)
    assert capital in video
    length = [ln for ln in texts["VIDEO_SCRIPT.md"].splitlines() if ln.startswith("**Length:**")]
    assert len(length) == 1 and capital in length[0], length
    said = float(re.search(r"\((\d+\.\d) s, ", length[0]).group(1))
    assert abs(said - DECK["video_seconds"]) < 0.05 and round(said) == claims.DECK_SECONDS
    rows = re.findall(r"^\| (\d+) \| \d+ to \d+ \|", texts["VIDEO_SCRIPT.md"], re.M)
    assert [int(r) for r in rows] == list(range(1, claims.DECK_SCENES + 1)), "the script's scene table has one row per scene"
    if "SUBMISSION.md" in texts:
        assert f"| {CUT} |" in texts["SUBMISSION.md"]
    for name, text in texts.items():
        for m in CUT_RX.finditer(text):
            assert (int(m.group(1)), int(m.group(2))) == (claims.DECK_SECONDS, claims.DECK_SCENES), (name, m.group(0))
        assert not re.search(r"\b(?:196|195\.8)(?:-second| s\b)|\bten scenes\b", text), name
        for n in re.findall(r"\b(\d+) scenes\b", text):
            assert int(n) == claims.DECK_SCENES, (name, n)


def test_the_first_frame_hold_is_said_once_and_as_rendered():
    script = (ROOT / "VIDEO_SCRIPT.md").read_text("utf-8")
    held = re.findall(r"first frame is held for (\d+\.\d) s", script)
    assert len(held) == 1, held
    for name, text in _texts().items():
        for h in re.findall(r"first frame (?:is )?held (?:for )?(\d+\.\d) s", text):
            assert h == held[0], (name, h)


def test_an_edited_cut_length_is_caught():
    readme = (ROOT / "README.md").read_text("utf-8")
    assert CUT in readme
    for wrong in (CUT.replace(f"a {claims.DECK_SECONDS}-second", f"a {claims.DECK_SECONDS - 26}-second"),
                  CUT.replace(f"in {claims.DECK_SCENES} scenes", f"in {claims.DECK_SCENES - 2} scenes")):
        assert claims.audit(readme.replace(CUT, wrong), tracked=claims.TRACKED_DOCS, only=("judges deck",))[1], wrong


def test_one_deck_and_no_stale_cut_in_the_script():
    script = (ROOT / "VIDEO_SCRIPT.md").read_text("utf-8")
    for gone in ("195.8 s", "ten scenes", "2.9 s", "Opening card, the lead", "Second card, the same size"):
        assert gone not in script, gone
    assert [s["scene"] for s in DECK["slides"]] == ["c0", "o1", "c2", "s1", "s0", "p1", "p2", "p3", "m5", "c6", "c7", "e1"]
    assert not (ROOT / "presentation.pdf").exists() and not (ROOT / "presentation.json").exists()


def test_truthfulness_fixes_stay_fixed():
    """cc25 refuter round: no stale lead, no 'not uploaded', no overstated claims."""
    texts = _texts()
    details, script = texts["docs/DETAILS.md"], texts["VIDEO_SCRIPT.md"]
    assert "not uploaded" not in details and "not yet uploaded" not in details and "Â" not in details
    assert details.count("precedent-demo.mp4") >= 2
    assert "At least eight datapacks, one Postgres cluster" in details and "Six datapacks" not in details
    video = re.search(r"- \*\*The video\.\*\*(.*?)\n- \*\*", details, re.S).group(1)
    assert "the title card" in video
    meko = (ROOT / "docs" / "MEKO_USAGE.md").read_text("utf-8")
    assert len(re.findall(r"^\| `precedent-", meko, re.M)) == 8
    assert ("With the AMP cluster configured, Meko is the only store; without it (offline, CI, tests, the live-demo workflow) "
            "the ledger is SQLite.") in meko
    assert "#6 and #7" not in script and "#6 and #7" not in (ROOT / "docs" / "presentation.json").read_text("utf-8")
    assert "Every number on screen" not in script and "Every number on the drawn cards and in the narration" in script
    if "SUBMISSION.md" in texts:
        assert "names the sessions that were" not in texts["SUBMISSION.md"]
        assert "lists who was told (none in the recorded case), what was stopped (1 open change), what shipped (1 line)" in texts["SUBMISSION.md"]


def test_live_pages_lead_with_the_current_result():
    for f in ("docs/dashboard.html", "docs/explain.html", "docs/trace.html", "bench/dashboard.py", "bench/trace.template.html"):
        t = (ROOT / f).read_text("utf-8")
        assert "45 of 60" not in t and "<b>0 of 15</b>" not in t, f
        assert "<b>8 of 9</b>" in t and "<b>1 of 9</b>" in t and "p = 0.0034" in t and "<b>1 of 8</b> against <b>1 of 8</b>" in t, f
        # the 7b headline never appears without its first run and its provenance (the README's sentences)
        assert ("7b was registered before it ran and became the lead after its result was known, when Experiment 7's primary arm was "
                "withdrawn (6 December). Its first run (Experiment 7's Aider part, not completed): 7 of 8 against 5 of 8.") in t, f
    # the judge-criteria table row in DETAILS carries the same hedge next to the 7b headline
    row = [ln for ln in (ROOT / "docs" / "DETAILS.md").read_text("utf-8").splitlines() if ln.startswith("| Impact and usefulness (25%) | Across repositories")]
    assert len(row) == 1
    assert "1 of 9 with Precedent (Experiment 7b, pre-registered; it was registered before it ran and became the lead after its result was known" in row[0]
    assert "its first run, not completed: 7 of 8 against 5 of 8, p = 0.57)" in row[0]


def test_round_two_truthfulness_fixes():
    """cc25 refuter round 2: only pull request #6 is re-checked; the receipt's 'who was told' is qualified; the script matches the card."""
    rx = re.compile(r"pull requests? #6 and\s+#7", re.S)
    files = ["README.md", "VIDEO_SCRIPT.md", "bench/claims.py", "docs/CAVEATS.md", "docs/DETAILS.md", "docs/METRICS.md", "docs/MEKO_USAGE.md",
             "docs/presentation.json"]
    for f in files:
        assert not rx.search((ROOT / f).read_text("utf-8")), f
    if SHEET.exists():
        assert not rx.search(SHEET.read_text("utf-8"))
    for f in ("docs/index.html", "bench/demo.template.html"):
        assert "names who was told (none in the recorded case)" in (ROOT / f).read_text("utf-8"), f
    assert "(none in the recorded case)" in (ROOT / "docs" / "DETAILS.md").read_text("utf-8")
    script = (ROOT / "VIDEO_SCRIPT.md").read_text("utf-8")
    deck = (ROOT / "docs" / "presentation.json").read_text("utf-8")
    for text in (script, deck):
        assert "7b's p = 0.0034 and" not in text
        assert "by the registered patterns alone, 7 of 9 against 1 of 9 (p = 0.0152)" in text
    assert "Experiment 6b, the same tool and model: Experiment 6b" not in script
    scene10 = [ln for ln in script.splitlines() if ln.startswith("8. **The receipts (scene 10)")]
    assert len(scene10) == 1 and "Design arguments" not in scene10[0] and "8B" not in scene10[0], scene10


def test_round_three_truthfulness_fixes():
    """cc25 refuter round 3: the script's 6b row is what the card draws; the recorded receipt's zero is said beside scene 11."""
    script = (ROOT / "VIDEO_SCRIPT.md").read_text("utf-8")
    deck = (ROOT / "docs" / "presentation.json").read_text("utf-8")
    row = [ln for ln in script.splitlines() if ln.startswith("| Experiment 6b: ")]
    assert len(row) == 1 and "Fisher exact p = 1.0, a tie" in row[0] and "(7 of 8 with the stale file)" not in row[0], row
    for text in (script, deck):
        assert '"0 agent sessions told, 1 open change stopped, 1 shipped line listed"' in text.replace('\\"', '"'), "scene 11 note"
        assert "docs/DETAILS.md: by the registered patterns alone" not in text
    assert "7b by-pattern test not drawn" in deck and "7b tests not drawn" not in deck
    assert "Every recall leaves a receipt of who was told (none in the recorded case)." in deck
    meko = (ROOT / "docs" / "MEKO_USAGE.md").read_text("utf-8")
    assert "These are the main ones the shipped code names:" in meko
    assert "can name the sessions that were told (none in the recorded case)" in meko
    assert "(none in the recorded case) and whether each was handed the notice" in (ROOT / "docs" / "DETAILS.md").read_text("utf-8")
