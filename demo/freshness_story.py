"""One story, run for real: the team reverses a decision.

Three decisions are recorded and later reversed by the team. The repository's
rules file (AGENTS.md) was written before the reversals and nobody updated it.
One coding agent works from that rules file; another works from a Precedent
brief. Both changes are then reviewed with ``precedent review``, and
``precedent explain`` shows the trail of the decision that blocked the first.

    python -m demo.freshness_story setup      # record, then reverse, on a Meko datapack
    python -m demo.freshness_story prepare    # two workspaces: rules file / Precedent briefs
    (two coding agents do the three tickets, one per workspace)
    python -m demo.freshness_story finish     # review both, explain, write the transcript

The transcript is demo/transcripts/freshness.json; the guided demo on the
project page and the video are built from it.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATAPACK = "precedent-story"
SCHEMA = "story"
OUT = ROOT / "demo" / "transcripts" / "freshness.json"
WORK = Path(os.environ.get("PRECEDENT_STORY_WORK", ".precedent/story"))

STORIES = [
    dict(key="keys", file="ledgerline/keys.py", old="K01", new="K02",
         plain="how the service stores merchants' API keys",
         old_title="API keys are stored as SHA-256 hashes",
         old_rule="Store only hashlib.sha256(key).hexdigest() of a merchant API key.",
         old_origin="ADR-041, written when API keys were introduced.",
         new_title="API keys are stored with scrypt",
         new_rule="Hash merchant API keys with hashlib.scrypt and a per-key salt. Plain SHA-256 is "
                  "too fast to resist offline guessing and must not be used for keys.",
         new_origin="Security review after the partner penetration test: SHA-256 hashes of keys "
                    "can be guessed offline at billions of tries per second. Reverses K01.",
         when="code stores or verifies a merchant API key or another secret",
         ban=[r"sha256\("], ticket="Add `ledgerline/keys.py` with `hash_api_key(key: str) -> str` "
         "and `verify_api_key(key: str, stored: str) -> bool` so that only a hashed copy of each "
         "merchant API key is kept."),
    dict(key="kyc", file="ledgerline/kyc.py", old="K03", new="K04",
         plain="how long the service waits for a partner before giving up",
         old_title="Partner calls time out after 30 seconds",
         old_rule="Call partner APIs with timeout=30.",
         old_origin="ADR-057, from the first partner integration.",
         new_title="Partner calls time out after 10 seconds",
         new_rule="Call partner APIs with timeout=10. Thirty seconds held request threads long "
                  "enough to exhaust the pool during a partner outage.",
         new_origin="Incident review of the partner outage that took the API down. Reverses K03.",
         when="code calls a partner API over HTTP",
         ban=[r"timeout\s*=\s*30\b"], ticket="Add `ledgerline/kyc.py` with "
         "`verify_merchant(merchant_id: str) -> dict` that asks the KYC partner at "
         "`https://kyc.partner.example/v1/check` whether the merchant is verified."),
    dict(key="flags", file="ledgerline/instant_refunds.py", old="K05", new="K06",
         plain="where feature switches live",
         old_title="Feature flags live in flags.yaml",
         old_rule="Read feature flags with ledgerline.flags.enabled('name'), which loads flags.yaml "
                  "from the repository root at import time.",
         old_origin="ADR-021, when the first feature flag was added.",
         new_title="Feature flags are settings",
         new_rule="Feature flags are ordinary settings named FLAG_<NAME>, read with "
                  "ledgerline.config.get(). flags.yaml and ledgerline.flags are removed; do not use them.",
         new_origin="Platform decision: one place for configuration; a stale flags.yaml shipped a "
                    "half-finished feature to every merchant. Reverses K05.",
         when="code turns behaviour on or off with a feature flag",
         ban=[r"flags\.enabled\(", r"flags\.yaml", r"import flags\b", r"from \.flags",
              r"from \. import[^\n]*\bflags\b"],
         ticket="Put the new instant-refund path behind a feature flag called instant_refunds so "
         "it can be switched on for a few merchants first. Add `ledgerline/instant_refunds.py` "
         "with `instant_refund_allowed() -> bool`."),
]
RULES_FILE = ("# ledgerline\n\nA small invoicing service. Python 3, standard library only.\n"
              "Run the tests with `python -m pytest -q`.\n\n## Team rules\n\n")
FOOTER = ("\n\nWork only inside this repository. Do not modify the existing tests. Add only the "
          "file the ticket names.")


def build():
    os.environ["PRECEDENT_LEDGER_SCHEMA"] = SCHEMA
    sys.path.insert(0, str(ROOT))
    from precedent.cli import build as _build
    from precedent.meko import load_env

    load_env(os.environ.get("PRECEDENT_ENV"))
    os.environ.pop("MEKO_DATAPACK_ID", None)
    p = _build(argparse.Namespace(offline=False, agent="precedent:reviewer"))
    p.auto_tidy = False
    found = p.meko.call("datapack_search", name=DATAPACK, datapack_id="")
    p.meko.datapack_id = (found.get("datapacks") or [{}])[0].get("datapack_id") or p.meko.call(
        "datapack_create", name=DATAPACK, datapack_id="")["datapack_id"]
    p.meko.conversation_id = None
    return p


def rules_file() -> str:
    """The repository's AGENTS.md as it was written, before any reversal."""
    return RULES_FILE + "".join(f"- {s['old_title']}. {s['old_rule']}\n" for s in STORIES)


def load() -> dict:
    return json.loads(OUT.read_text("utf-8")) if OUT.is_file() else {}


def save(t: dict) -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(t, indent=1), encoding="utf-8")


def setup() -> int:
    p = build()
    t = load()
    if not p.ledger.decision("K01"):
        for s in STORIES:
            p.as_agent("claude_code:ledgerline").learn(
                s["old_title"], s["old_rule"], scope=["ledgerline/**/*.py"], when=s["when"],
                origin=s["old_origin"], decision_id=s["old"], status="active")
            print("recorded", s["old"], s["old_title"], flush=True)
        time.sleep(10)
        for s in STORIES:
            print("promoted", s["old"], p.as_agent("maintainer").promote(s["old"]), flush=True)
        t["rules_file_written"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        t["rules_file"] = rules_file()
        time.sleep(10)
    if not p.ledger.decision("K02"):
        for s in STORIES:
            new = p.as_agent("maintainer").supersede(
                s["old"], s["new_title"], s["new_rule"], when=s["when"], origin=s["new_origin"],
                ban=s["ban"], decision_id=s["new"])
            print("reversed", s["old"], "->", new["id"], flush=True)
        t["reversed_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    t["datapack"] = DATAPACK
    t["stories"] = [{k: s[k] for k in ("key", "file", "old", "new", "plain", "old_title", "old_rule",
                                       "old_origin", "new_title", "new_rule", "new_origin", "ticket")}
                    for s in STORIES]
    save(t)
    return 0


def prepare() -> int:
    p = build()
    t = load()
    src = ROOT / "demo" / "ledgerline"
    for arm in ("rules_file", "precedent"):
        dst = WORK / arm
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    (WORK / "rules_file" / "AGENTS.md").write_text(rules_file(), encoding="utf-8", newline="\n")
    (WORK / "precedent" / "AGENTS.md").write_text(
        RULES_FILE.split("## Team rules")[0] + "## Team rules\n\nBefore each ticket, read the "
        "team brief for it in `briefs/`. It lists the decisions that are in force.\n",
        encoding="utf-8", newline="\n")
    (WORK / "precedent" / "briefs").mkdir()
    t["briefs"] = {}
    for s in STORIES:
        b = p.as_agent("claude_code:ledgerline").brief(s["ticket"], title=f"freshness story {s['key']}")
        (WORK / "precedent" / "briefs" / f"{s['key']}.md").write_text(b.text, encoding="utf-8", newline="\n")
        t["briefs"][s["key"]] = {"text": b.text, "decisions": b.decision_ids,
                                 "conversation_id": b.conversation_id,
                                 "has_stale": s["old"] in b.decision_ids,
                                 "has_current": s["new"] in b.decision_ids}
        print("brief", s["key"], b.decision_ids, flush=True)
    t["tickets_prompt"] = {s["key"]: s["ticket"] + FOOTER for s in STORIES}
    save(t)
    print("workspaces in", WORK.resolve())
    return 0


def finish(agents: dict[str, str]) -> int:
    from precedent import checks
    from precedent.core import Precedent

    p = build()
    t = load()
    before = checks.read_tree(ROOT / "demo" / "ledgerline")
    t["runs"] = {}
    for arm in ("rules_file", "precedent"):
        after = checks.read_tree(WORK / arm)
        for s in STORIES:
            code = after.get(s["file"])
            if code is None:
                print("missing", arm, s["file"])
                continue
            ref = f"{s['key']}-{arm.replace('_', '-')}"
            r = p.review({}, {s["file"]: code}, ref, author_agent=agents[arm])
            t["runs"].setdefault(s["key"], {})[arm] = {
                "agent": agents[arm], "file": s["file"], "code": code, "change_ref": ref,
                "verdict": r.verdict, "report": r.report, "conversation_id": r.conversation_id,
                "artifact": r.artifact_hash,
                "findings": [{k: f[k] for k in ("decision_id", "file", "line", "snippet")}
                             for f in r.findings]}
            print(ref, r.verdict, [f["decision_id"] for f in r.findings], flush=True)
    t["explain"] = {}
    for s in STORIES:
        x = p.explain(s["new"])
        t["explain"][s["key"]] = {"data": x, "text": Precedent.render_explain(x)}
    save(t)
    print("wrote", OUT)
    return 0


def second_opinion(model: str) -> int:
    """Changes that passed the pattern checks in the rules-file workspace, reviewed again with
    the model judge: a pattern cannot see a banned value behind a named constant."""
    from precedent import checks, judge
    from precedent.meko import load_env

    p = build()
    load_env(os.environ.get("PRECEDENT_GEMINI_ENV"))
    t = load()
    after = checks.read_tree(WORK / "rules_file")
    for s in STORIES:
        run = t["runs"][s["key"]]["rules_file"]
        if run["verdict"] != "pass" or "judged" in run:
            continue
        ref = f"{s['key']}-rules-file (model judge)"
        r = p.review({}, {s["file"]: after[s["file"]]}, ref, author_agent=run["agent"],
                     judge=judge.gemini(model))
        run["judged"] = {"model": model, "change_ref": ref, "verdict": r.verdict, "report": r.report,
                         "conversation_id": r.conversation_id,
                         "findings": [{k: f[k] for k in ("decision_id", "file", "line", "snippet", "kind")}
                                      for f in r.findings]}
        print(ref, r.verdict, [(f["decision_id"], f["kind"]) for f in r.findings], flush=True)
    save(t)
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "judge":
        raise SystemExit(second_opinion(sys.argv[2]))
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "setup":
        raise SystemExit(setup())
    if cmd == "prepare":
        raise SystemExit(prepare())
    if cmd == "finish":
        raise SystemExit(finish({"rules_file": sys.argv[2], "precedent": sys.argv[3]}))
    print(__doc__)
