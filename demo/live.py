"""Live demo: the reversed-decision story, run now against a real Meko datapack.

    export MEKO_API_KEY=mko_tkn_...        # your own key; the free tier is enough
    python -m demo.live

It takes about a minute and about ten Meko calls. In a datapack called
``precedent-live-demo`` in your account it

  1. records a team decision from an agent session (API keys are SHA-256 hashes),
  2. reverses it (API keys are hashed with scrypt), as a maintainer would,
  3. asks for a brief for a ticket and shows that only the rule in force comes back,
  4. reviews the change an agent wrote from a stale rules file (blocked) and the change
     an agent wrote from the brief (passed),
  5. prints ``precedent explain`` for the decision, with links to the traces in the portal.

The two changes are the files real agents wrote in the recorded story
(demo/transcripts/freshness.json); everything else happens live. Without AMP_* settings the
ledger is a local SQLite file. The same script runs in this repository's "live-demo" workflow.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATAPACK = "precedent-live-demo"


def main() -> int:
    sys.path.insert(0, str(ROOT))
    from demo.freshness_story import STORIES
    from precedent.cli import build
    from precedent.core import Precedent
    from precedent.meko import load_env

    load_env(os.environ.get("PRECEDENT_ENV"))
    os.environ.setdefault("PRECEDENT_LEDGER_SCHEMA", "live_demo")
    os.environ.setdefault("PRECEDENT_LEDGER_SQLITE", ".precedent/live-demo.db")
    os.environ.pop("MEKO_DATAPACK_ID", None)
    run = time.strftime("%m%d%H%M", time.gmtime())
    say = lambda *a: print(*a, flush=True)  # noqa: E731
    p = build(argparse.Namespace(offline=False, agent="precedent:reviewer"))
    p.auto_tidy = False
    found = p.meko.call("datapack_search", name=DATAPACK, datapack_id="")
    p.meko.datapack_id = (found.get("datapacks") or [{}])[0].get("datapack_id") or p.meko.call(
        "datapack_create", name=DATAPACK, datapack_id="")["datapack_id"]
    p.meko.conversation_id = None
    s = STORIES[0]
    old_id, new_id = f"L{run}A", f"L{run}B"
    say(f"# Live run {run} on Meko datapack `{DATAPACK}` ({p.meko.datapack_id})\n")
    p.as_agent("claude_code:ledgerline").learn(
        s["old_title"], s["old_rule"], scope=["ledgerline/**/*.py"], when=s["when"],
        origin=s["old_origin"], decision_id=old_id, status="active")
    say(f"1. An agent session recorded **{old_id}**: {s['old_title']}.")
    time.sleep(6)
    p.as_agent("maintainer").supersede(old_id, s["new_title"], s["new_rule"], when=s["when"],
                                       origin=s["new_origin"].replace("K01", old_id),
                                       ban=s["ban"], decision_id=new_id)
    say(f"2. A maintainer reversed it. **{new_id}**: {s['new_title']}. {old_id} stays in the ledger as history.")
    time.sleep(6)
    b = p.as_agent("opencode:ledgerline").brief(s["ticket"], title=f"live demo {run}")
    say(f"3. Brief for the ticket carries: {', '.join(b.decision_ids) or 'nothing'}. "
        f"Reversed rule in the brief: **{'yes' if old_id in b.decision_ids else 'no'}**; "
        f"rule in force in the brief: **{'yes' if new_id in b.decision_ids else 'no'}**.")
    t = json.loads((ROOT / "demo/transcripts/freshness.json").read_text("utf-8"))["runs"]["keys"]
    verdicts = {}
    for arm, label in (("rules_file", "written from the stale rules file"),
                       ("precedent", "written from a Precedent brief")):
        r = p.review({}, {s["file"]: t[arm]["code"]}, f"live-{run}-{arm.replace('_', '-')}",
                     author_agent=f"agent:{arm}")
        verdicts[arm] = r.verdict
        where = "; ".join(f"{f['decision_id']} at {f['file']}:{f['line']}" for f in r.findings)
        say(f"4. Review of the change {label}: **{r.verdict.upper()}**" + (f" ({where})" if where else "") +
            f". Trace: {Precedent.PORTAL.format(dp=p.meko.datapack_id, cid=str(r.conversation_id).replace('-', ''))}")
    say("\n5. `precedent explain " + new_id + "`\n\n```")
    say(Precedent.render_explain(p.explain(new_id)))
    say("```")
    ok = (old_id not in b.decision_ids and new_id in b.decision_ids
          and verdicts == {"rules_file": "block", "precedent": "pass"})
    say("\nResult: " + ("the reversed rule did not reach the agent, the stale change was blocked and the "
                        "current one passed." if ok else "NOT as expected; see the lines above."))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
