"""The README's headline chart, drawn from bench/claims.py: docs/headline.svg.

    python -m bench.headline_chart            # writes docs/headline.svg
    python -m bench.headline_chart --check    # exit 1 if the file on disk differs from what the claims give

Three pairs of bars, "Changes written to the old rule", all Aider on the same free model: Experiment 7b (the lead),
Aider's first run in Experiment 7 (not completed, always shown with it), each with the repository's own stale rules files
against the same files plus Precedent; and, as prominent, Experiment 6b (cc24), a rules file updated at once against
Precedent, which did as well. Counted after every "neither" was read.
No library: the SVG is written by hand, 800 px wide, no text under 14 px. The three colours (#d55e00, #009e73, #0072b2,
Okabe-Ito) keep apart under the common colour-vision deficiencies; every bar also carries its count and its n as text.
"""
from __future__ import annotations

import sys
from pathlib import Path
from xml.sax.saxutils import escape

from bench import claims

OUT = Path(__file__).resolve().parent.parent / "docs" / "headline.svg"
STALE, PREC, INK, MUTED, GRID = "#d55e00", "#0072b2", "#191919", "#555555", "#dddddd"
UPDATED = "#009e73"
TITLE = "Changes written to the old rule"
LEGEND = ("The repository's own rules files, in sync with each other but stale", "A rules file updated at once with the new rule",
          "With Precedent: a brief from Meko (left); the recall notice to running sessions (right, 6b)")


def data() -> list[dict]:
    b, first, k = claims.X7R, claims.X7B, claims.X6B
    assert b["n"] == b["n_p"] and b["completed"] and not first["completed"]
    return [{"tool": "Aider, across repos", "exp": "Experiment 7b", "n": b["n"], "stale": b["s"], "prec": b["p"], "control": STALE},
            {"tool": "Aider, first run", "exp": "Experiment 7, not completed", "n": first["n"], "stale": first["s"], "prec": first["p"],
             "control": STALE},
            {"tool": "Aider, one repo", "exp": "Experiment 6b", "n": k["n"], "stale": k["s"], "prec": k["p"], "control": UPDATED}]


def caption() -> list[str]:
    return ["Left and middle: a rule was reversed in one repository; the tickets were done in another, whose own rules",
            "files were in sync with each other but stale (written before the rule changed); with Precedent, the same files",
            "plus its brief. Right: sessions in flight in one repository; a file updated at once did as well as Precedent.",
            "Aider on one free Gemini model throughout, each test registered before it ran. The first run was not",
            "completed; the rerun changed three things at once."]


def svg() -> str:
    rows = data()
    top, base, x0, x1 = 168, 368, 70, 770                    # plot box; one y scale for the three pairs: 0 to the largest n
    n = max(r["n"] for r in rows)
    y = lambda v: base - (base - top) * v / n
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 540" width="800" height="540" role="img" '
         f'aria-labelledby="t d" font-family="Segoe UI, Helvetica, Arial, sans-serif">',
         f'<title id="t">{escape(TITLE)}</title>',
         '<desc id="d">' + escape("; ".join(f"{r['tool']} ({r['exp']}): {r['stale']} of {r['n']} with "
                                            + ("the repository's own stale rules files" if r["control"] == STALE else "a rules file updated at once")
                                            + f", {r['prec']} of {r['n']} with Precedent" for r in rows)) + "</desc>",
         '<rect width="800" height="540" fill="#ffffff"/>',
         f'<text x="24" y="38" font-size="24" font-weight="700" fill="{INK}">{escape(TITLE)}</text>',
         f'<rect x="24" y="58" width="16" height="16" rx="3" fill="{STALE}"/>',
         f'<text x="48" y="71" font-size="15" fill="{INK}">{escape(LEGEND[0])}</text>',
         f'<rect x="24" y="84" width="16" height="16" rx="3" fill="{UPDATED}"/>',
         f'<text x="48" y="97" font-size="15" fill="{INK}">{escape(LEGEND[1])}</text>',
         f'<rect x="24" y="110" width="16" height="16" rx="3" fill="{PREC}"/>',
         f'<text x="48" y="123" font-size="15" fill="{INK}">{escape(LEGEND[2])}</text>']
    for v in (0, 3, 6, 9):
        if v <= n:
            o.append(f'<line x1="{x0}" y1="{y(v):.1f}" x2="{x1}" y2="{y(v):.1f}" stroke="{GRID if v else MUTED}" stroke-width="1"/>')
            o.append(f'<text x="{x0 - 10}" y="{y(v) + 5:.1f}" font-size="14" text-anchor="end" fill="{MUTED}">{v}</text>')
    o.append(f'<text x="24" y="{top - 12}" font-size="14" fill="{MUTED}">changes written to the old rule (n per arm under each pair)</text>')
    w, gap = 92, 2
    for i, r in enumerate(rows):
        cx = x0 + (x1 - x0) * (2 * i + 1) / (2 * len(rows))
        for j, (key, colour) in enumerate((("stale", r["control"]), ("prec", PREC))):
            v = r[key]
            bx = cx - w - gap / 2 if j == 0 else cx + gap / 2
            h = base - y(v)
            if v:
                o.append(f'<path d="M{bx:.1f},{base} v{-(h - 4):.1f} q0,-4 4,-4 h{w - 8} q4,0 4,4 v{h - 4:.1f} z" fill="{colour}"/>')
            else:
                o.append(f'<rect x="{bx:.1f}" y="{base - 3}" width="{w}" height="3" fill="{colour}"/>')
            o.append(f'<text x="{bx + w / 2:.1f}" y="{y(v) - 10:.1f}" font-size="20" font-weight="700" text-anchor="middle" fill="{INK}">'
                     f'{v} of {r["n"]}</text>')
        o.append(f'<text x="{cx:.1f}" y="{base + 26}" font-size="18" font-weight="700" text-anchor="middle" fill="{INK}">{escape(r["tool"])}</text>')
        o.append(f'<text x="{cx:.1f}" y="{base + 46}" font-size="14" text-anchor="middle" fill="{MUTED}">{escape(r["exp"])}, n = {r["n"]} per arm</text>')
    for k, line in enumerate(caption()):
        o.append(f'<text x="24" y="{base + 76 + 19 * k}" font-size="14" fill="{INK}">{escape(line)}</text>')
    o.append("</svg>")
    return "\n".join(o) + "\n"


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    text = svg()
    if "--check" in argv:
        same = OUT.exists() and OUT.read_text("utf-8") == text
        print("docs/headline.svg", "is current" if same else "DIFFERS from bench/claims.py")
        return 0 if same else 1
    OUT.write_text(text, encoding="utf-8", newline="\n")
    print("wrote", OUT, len(text), "bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
