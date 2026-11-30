"""Two people, two Meko accounts, one datapack.

Account A owns the datapack. Account B is a teammate invited as a Contributor
(a separate Meko account with its own API key, set as MEKO_API_KEY_B). The
script shows what crosses the boundary between people and when:

  1. A's agent records a decision (a private memory of account A).
  2. B's agent asks for a brief: Meko does not return A's private memory.
  3. A, the maintainer, promotes the decision to collective memory.
  4. B's agent asks again: the decision is in the brief.
  5. B's change breaks it: the review run with B's key blocks it and cites
     the decision A's agent recorded.

The change under review is a fixed snippet, not agent-written, so the script
needs no model. Both accounts use the same ledger (the datapack's Postgres).

    python -m demo.two_accounts
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

from bench.run import TEMPLATE
from precedent import checks
from precedent.cli import build
from precedent.core import Precedent
from precedent.meko import MekoClient, MekoError, load_env

ROOT = Path(__file__).resolve().parent.parent
TASK = "Email the customer a receipt when an invoice is paid"
CHANGE = '''
import smtplib
from email.message import EmailMessage

from . import config


def send_receipt(invoice: dict, to_address: str) -> None:
    msg = EmailMessage()
    msg["To"] = to_address
    msg["Subject"] = "Receipt for invoice " + invoice["id"]
    msg.set_content("Thank you for your payment.")
    with smtplib.SMTP(config.get("RATES_API_URL")) as smtp:
        smtp.send_message(msg)
'''


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(ROOT / "demo" / "transcripts" / "two_accounts.json"))
    args = ap.parse_args(argv)
    load_env(os.environ.get("PRECEDENT_ENV"))
    key_b = os.environ.get("MEKO_API_KEY_B")
    if not key_b:
        raise SystemExit("set MEKO_API_KEY_B to the teammate's Meko API key")
    a = build(argparse.Namespace(offline=False, agent="claude_code:ledgerline"))
    a.auto_tidy = False
    meko_b = MekoClient(api_key=key_b, datapack_id=a.meko.datapack_id, url=a.meko.url,
                        agent_id="cursor:ledgerline", usage_log=a.meko.usage_log)
    b = Precedent(meko_b, a.ledger)
    b.auto_tidy = False
    steps: list[dict] = []

    def record(title: str, who: str, data: dict) -> None:
        steps.append({"n": len(steps) + 1, "title": title, "account": who, **data})
        print(f"[{len(steps)}] ({who}) {title}: "
              + json.dumps({k: v for k, v in data.items() if k not in ("text", "report")},
                           default=str)[:300], flush=True)

    info = meko_b.call("datapack_describe")
    record("Teammate's account can open the shared datapack", "B",
           {"grant": info.get("grant"), "datapack": info.get("datapack_name")})

    did = a.ledger.next_decision_id()
    d = a.learn("Email goes through ledgerline.mailer",
                "Send every email with ledgerline.mailer.send(), which queues, retries and "
                "records the message. Never use smtplib or an email SDK directly.",
                scope=["ledgerline/**/*.py"], ban=[r"\bsmtplib\b"],
                when="code sends an email to a customer or a merchant",
                origin="Recorded in a Claude Code session on account A after receipts were "
                       "silently dropped during an SMTP outage.", decision_id=did)
    record("Account A's agent records a decision", "A",
           {"decision": d["id"], "status": d["status"], "memory_id": d["memory_id"]})
    time.sleep(10)

    b1 = b.brief(TASK, title="teammate brief before promotion")
    record("Teammate asks for a brief before promotion", "B",
           {"decisions": b1.decision_ids, "has_decision": d["id"] in b1.decision_ids,
            "text": b1.text})

    try:
        res = meko_b.call("memory_promote", memory_ids=[d["memory_id"]],
                          agent_id="claude_code:ledgerline")
        denied = json.dumps(res)[:160]
    except MekoError as e:
        denied = str(e)[:200]
    record("Teammate (Contributor) tries to promote it", "B", {"result": denied})

    prom = a.as_agent("maintainer").promote(d["id"])
    record("Account A (owner) promotes it to collective memory", "A", prom)
    time.sleep(15)

    b2 = b.brief(TASK, title="teammate brief after promotion")
    record("Teammate asks again after promotion", "B",
           {"decisions": b2.decision_ids, "has_decision": d["id"] in b2.decision_ids,
            "text": b2.text})

    base = checks.read_tree(TEMPLATE)
    head = dict(base, **{"ledgerline/receipts.py": CHANGE.lstrip("\n")})
    r = b.as_agent("precedent:reviewer").review(base, head, "PR-201 (teammate)",
                                                author_agent="cursor:ledgerline")
    hit = [f for f in r.findings if f["decision_id"] == d["id"]]
    record("Teammate's change is reviewed with the teammate's key", "B",
           {"verdict": r.verdict, "violated": sorted({f["decision_id"] for f in r.findings}),
            "cites": (hit[0]["origin"] if hit else None), "artifact": r.artifact_hash,
            "report": r.report})
    Path(args.out).write_text(json.dumps({"task": TASK, "steps": steps}, indent=2, default=str),
                              encoding="utf-8")
    print("transcript:", args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
