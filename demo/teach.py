"""Record the remaining session-learned decisions of the demo project.

    python -m demo.teach D08:claude_code:ledgerline D11:opencode-big:ledgerline [--promote D08]

Each argument is ``<decision id>:<agent identity>``; the decision text comes
from demo/standards/decisions.json. (D12 is taught by demo/story.py.)
"""
from __future__ import annotations

import argparse
import sys

from precedent.cli import build

from .story import spec


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pairs", nargs="+")
    ap.add_argument("--promote", action="append", default=[])
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args(argv)
    p = build(argparse.Namespace(offline=args.offline, agent="maintainer"))
    for pair in args.pairs:
        did, agent = pair.split(":", 1)
        if p.ledger.decision(did):
            print(f"{did} already recorded; skipped")
            continue
        d = spec(did)
        out = p.as_agent(agent).learn(d["title"], d["rule"], scope=d["scope"], ban=d["ban"],
                                      require=d["require"], trigger=d["trigger"],
                                      origin=d["origin"], decision_id=did, when=d.get("when", ""))
        print(f"{did} recorded as {out['status']} by {agent} (memory {out['memory_id']})")
    for did in args.promote:
        print(p.promote(did))
    if hasattr(p.meko, "s"):
        from precedent.cli import save_offline

        save_offline(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
