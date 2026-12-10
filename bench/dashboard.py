"""Render the benchmark summary and the live story as one static HTML page.

    python -m bench.dashboard --label main        # writes docs/dashboard.html

The page embeds its data, has no external dependencies, and offers a table
view of every chart.
"""
from __future__ import annotations

import argparse
import html
import json
from pathlib import Path

from .report import ARM_NAME, ARM_ORDER, load, summarise

ROOT = Path(__file__).resolve().parent.parent
COLOR = {"none": "#257de0", "stuffed": "#f47230", "precedent": "#00b894"}

CSS = """
:root{--surface:#ffffff;--panel:#f7f8fa;--text:#191919;--muted:#666666;--grid:#e3e5e8;
--s1:#257de0;--s2:#f47230;--s3:#00b894;--good:#0aac23;--critical:#dc3c3d}
*{box-sizing:border-box}body{margin:0;background:var(--surface);color:var(--text);
font:15px/1.5 "Segoe UI",Helvetica,Arial,sans-serif}
main{max-width:1180px;margin:0 auto;padding:28px 28px 60px}
h1{font-size:28px;margin:0 0 4px}h2{font-size:19px;margin:36px 0 6px}
p.lead{color:var(--muted);margin:0 0 18px;max-width:860px}
.tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin:18px 0 6px}
.tile{background:var(--panel);border-radius:10px;padding:16px 18px}
.tile .v{font-size:30px;font-weight:650;letter-spacing:-.5px}
.tile .l{color:var(--muted);font-size:13px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:22px}
.card{border:1px solid var(--grid);border-radius:10px;padding:16px 18px}
.card h3{margin:0 0 2px;font-size:15px}.card .sub{color:var(--muted);font-size:13px;margin-bottom:8px}
.legend{display:flex;gap:16px;font-size:13px;color:var(--text);margin:6px 0 2px}
.legend i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:6px}
svg text{font-family:inherit;fill:var(--text)}svg .muted{fill:var(--muted)}
.bar{cursor:default}.bar:hover{opacity:.82}
table{border-collapse:collapse;width:100%;font-size:13.5px;margin-top:8px}
th,td{padding:6px 10px;border-bottom:1px solid var(--grid);text-align:right}
th:first-child,td:first-child,th:nth-child(2),td:nth-child(2){text-align:left}
th{color:var(--muted);font-weight:600}details{margin-top:8px}summary{cursor:pointer;color:var(--muted);font-size:13px}
#tip{position:fixed;pointer-events:none;background:#191919;color:#fff;padding:6px 9px;border-radius:6px;
font-size:12.5px;opacity:0;transition:opacity .08s;max-width:280px;z-index:9}
ol.story{list-style:none;padding:0;margin:10px 0 0;counter-reset:s}
ol.story li{counter-increment:s;display:grid;grid-template-columns:34px 1fr;gap:6px 10px;padding:10px 0;
border-bottom:1px solid var(--grid)}
ol.story li:before{content:counter(s);width:26px;height:26px;border-radius:50%;background:var(--panel);
display:grid;place-items:center;font-size:13px;font-weight:600}
.who{font-size:12.5px;color:var(--muted)}.pill{display:inline-block;padding:1px 8px;border-radius:10px;
font-size:12.5px;font-weight:600;margin-left:6px}.pass{background:#e7f6ea;color:#006c10}
.block{background:#fbe9e9;color:#a11d1e}code{background:var(--panel);padding:1px 5px;border-radius:4px;font-size:13px}
.note{color:var(--muted);font-size:13px;margin-top:8px}
"""

JS = """
const tip=document.getElementById('tip');
document.querySelectorAll('[data-tip]').forEach(el=>{
 el.addEventListener('mousemove',e=>{tip.textContent=el.dataset.tip;tip.style.opacity=1;
  tip.style.left=Math.min(e.clientX+14,innerWidth-300)+'px';tip.style.top=(e.clientY+14)+'px'});
 el.addEventListener('mouseleave',()=>tip.style.opacity=0)});
"""


def esc(x) -> str:
    return html.escape(str(x))


def bars(cells: list[dict], key: str, fmt, title: str, sub: str, unit: str) -> str:
    """Grouped horizontal bars: one group per model, one bar per arm, one axis."""
    models = sorted({c["model"] for c in cells})
    vmax = max([c[key] for c in cells] + [1e-9])
    left, width, bar_h, gap, group_gap = 150, 560, 22, 2, 22
    y = 6
    parts = []
    for m in models:
        parts.append(f'<text x="0" y="{y + 15}" font-size="13" font-weight="600">'
                     f'{esc(m.split("/")[-1])}</text>')
        for arm in ARM_ORDER:
            c = next((c for c in cells if c["model"] == m and c["arm"] == arm), None)
            if c is None:
                continue
            w = max(2, round(width * c[key] / vmax)) if c[key] else 2
            label = fmt(c)
            parts.append(
                f'<g class="bar" data-tip="{esc(ARM_NAME[arm])}: {esc(label)} {esc(unit)} '
                f'({c["runs"]} runs)">'
                f'<rect x="{left}" y="{y}" width="{width}" height="{bar_h}" fill="transparent"/>'
                f'<path d="M{left} {y}h{w - 4}a4 4 0 0 1 4 4v{bar_h - 8}a4 4 0 0 1 -4 4h-{w - 4}z" '
                f'fill="{COLOR[arm]}"/>'
                f'<text x="{left + w + 8}" y="{y + 15}" font-size="13">{esc(label)}</text></g>')
            y += bar_h + gap
        y += group_gap
    height = y
    legend = "".join(f'<span><i style="background:{COLOR[a]}"></i>{esc(ARM_NAME[a])}</span>'
                     for a in ARM_ORDER)
    rows = "".join(
        f"<tr><td>{esc(c['model'].split('/')[-1])}</td><td>{esc(ARM_NAME[c['arm']])}</td>"
        f"<td>{esc(fmt(c))}</td><td>{c['runs']}</td></tr>" for c in cells)
    return (f'<div class="card"><h3>{esc(title)}</h3><div class="sub">{esc(sub)}</div>'
            f'<div class="legend">{legend}</div>'
            f'<svg viewBox="0 0 800 {height}" width="100%" role="img" aria-label="{esc(title)}">'
            f'<line x1="{left}" y1="0" x2="{left}" y2="{height - group_gap + 6}" stroke="#c9ccd1"/>'
            + "".join(parts) + "</svg>"
            f'<details><summary>Table view</summary><table><tr><th>Model</th><th>Arm</th>'
            f'<th>{esc(unit)}</th><th>Runs</th></tr>{rows}</table></details></div>')


def story_html(path: Path) -> str:
    if not path.is_file():
        return ""
    story = json.loads(path.read_text(encoding="utf-8"))
    items = []
    for st in story["steps"]:
        extra = ""
        if "verdict" in st:
            v = st["verdict"]
            extra += f'<span class="pill {esc(v)}">{esc(v.upper())}</span>'
            if st.get("violated"):
                extra += f' violates <code>{esc(", ".join(st["violated"]))}</code>'
        if "decisions" in st:
            extra += f' brief: <code>{esc(", ".join(st["decisions"]))}</code>'
            if st.get("tokens"):
                extra += f' ({st["tokens"]} tokens)'
        if "decision" in st:
            extra += f' <code>{esc(st["decision"])}</code> {esc(st.get("title", ""))} ({esc(st["status"])})'
        if "run" in st:
            r = st["run"]
            extra += (f' {r["steps"]} steps, {r["seconds"]}s, '
                      f'{r["prompt_tokens"]:,} prompt tokens')
        items.append(f'<li><div><div>{esc(st["title"])}{extra}</div>'
                     f'<div class="who">{esc(st["agent"])}</div></div></li>')
    return ('<h2>Learn once, apply everywhere (live run)</h2><p class="lead">One feature, two '
            'different coding agents, one decision recorded from a third tool in between. Every '
            'line below is from the saved transcript of a real run.</p>'
            f'<ol class="story">{"".join(items)}</ol>')


def render(s: dict, story_path: Path, extra: dict) -> str:
    p = s["pooled"]

    def pct(arm):
        return f"{100 * p[arm]['violation_rate']:.0f}%" if arm in p else "n/a"

    ratio = (p["stuffed"]["context_tokens"] / p["precedent"]["context_tokens"]
             if "stuffed" in p and "precedent" in p and p["precedent"]["context_tokens"] else 0)
    tiles = [
        (pct("none") + " → " + pct("precedent"), "decision checks violated: no shared context → Precedent"),
        (f"{ratio:.0f}x", "fewer context tokens than the stuffed rules file"),
        (f"{p.get('precedent', {}).get('context_tokens', 0):,}", "context tokens per task with Precedent"),
        (str(sum(c["runs"] for c in s["cells"])), "graded agent runs"),
    ]
    tile_html = "".join(f'<div class="tile"><div class="v">{esc(v)}</div><div class="l">{esc(l)}</div></div>'
                        for v, l in tiles)
    charts = (
        bars(s["cells"], "violation_rate",
             lambda c: f"{c['violations']}/{c['checks']} ({100 * c['violation_rate']:.0f}%)",
             "Team decisions violated", "Applicable decision checks failed, lower is better",
             "checks violated")
        + bars(s["cells"], "context_tokens", lambda c: f"{c['context_tokens']:,}",
               "Shared context sent with each task", "Tokens added to the agent's instructions",
               "context tokens")
        + bars(s["cells"], "prompt_tokens", lambda c: f"{c['prompt_tokens']:,}",
               "Prompt tokens the model read per run",
               "Agent-reported, summed over every step of the run (cached and uncached)",
               "prompt tokens")
        + bars(s["cells"], "functional_pass", lambda c: f"{c['functional_pass']}/{c['runs']}",
               "Hidden functional test passed", "Quality check that does not depend on the rules",
               "runs passed"))
    dec_rows = "".join(
        f"<tr><td>{esc(d)}</td><td>{esc(extra.get('titles', {}).get(d, ''))}</td>" + "".join(
            f"<td>{arms[a][0]}/{arms[a][1]}</td>" if a in arms else "<td>-</td>" for a in ARM_ORDER)
        + "</tr>" for d, arms in s["per_decision"].items())
    recalls = [c.get("brief_recall") for c in s["cells"] if c.get("brief_recall") is not None]
    precisions = [c.get("brief_precision") for c in s["cells"] if c.get("brief_precision") is not None]
    rel = (f"Brief recall {sum(recalls) / len(recalls):.2f}, precision "
           f"{sum(precisions) / len(precisions):.2f} against the tickets' ground-truth decisions."
           if recalls and precisions else "")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Precedent: measured results</title>
<style>{CSS}</style></head><body><main>
<h1>Precedent: measured results</h1>
<p class="lead">{extra["tickets"]} feature tickets on the ledgerline demo project, run headless by real coding agents
under three context arms. Violations are counted by deterministic checks on the lines each agent added;
token figures are the agents' own. Context sizes use {esc(s.get('token_method') or 'a tokenizer')}.</p>
<p class="lead" style="font-size:19px">Across repositories, when each repository's own rules files were in sync with each other but stale, an agent (Aider on a free Gemini model) shipped the reversed rule in <b>8 of 9</b> tickets, and with Precedent in <b>1 of 9</b> (Experiment 7b, pre-registered; Fisher exact p = 0.0034). 7b was registered before it ran and became the lead after its result was known, when Experiment 7's primary arm was withdrawn (6 December). Its first run (Experiment 7's Aider part, not completed): 7 of 8 against 5 of 8. In one repository, a rules file updated at once did as well as Precedent: <b>1 of 8</b> against <b>1 of 8</b> (Experiment 6b, a tie). Small samples, free models; results from the withdrawn tool integration are not shown here. <a href="https://github.com/kaushik-srinivasan/precedent/blob/main/docs/DETAILS.md#honest-limits">Every limit</a>.</p>
<p class="lead"><a href="./"><b>Try a ticket yourself</b>, nothing to install.</a></p>
<p class="lead"><a href="trace.html"><b>Why was a change blocked?</b> Pick any blocked change and see the decision, its
source, what replaced it and the Meko trace.</a></p>
<p class="lead"><a href="recall.html">What happened when a rule changed (the receipt)</a></p>
<div class="tiles">{tile_html}</div>
<h2>Benchmark</h2><div class="grid">{charts}</div>
<h2>Which decisions get broken</h2>
<p class="lead">Violations / applicable checks, all models pooled. {esc(rel)}</p>
<table><tr><th>Decision</th><th>Title</th>{''.join(f'<th>{esc(ARM_NAME[a])}</th>' for a in ARM_ORDER)}</tr>
{dec_rows}</table>
{story_html(story_path)}
<p class="note">Reproduce: <code>python -m bench.run --model &lt;model&gt; --label main</code>, then
<code>python -m bench.dashboard --label main</code>. Method and caveats: docs/METRICS.md.</p>
</main><div id="tip"></div><script>{JS}</script></body></html>"""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--label", default="main")
    ap.add_argument("--out", default=str(ROOT / "docs" / "dashboard.html"))
    args = ap.parse_args(argv)
    rows = load(args.label)
    s = summarise(rows)
    decisions = json.loads((ROOT / "demo" / "standards" / "decisions.json").read_text("utf-8"))
    extra = {"titles": {d["id"]: d["title"] for d in decisions},
             "tickets": len({r["task"] for r in rows})}
    Path(args.out).write_text(
        render(s, ROOT / "demo" / "transcripts" / "story.json", extra), encoding="utf-8")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
