"""Does writing a reversal back into Meko change what Meko alone returns?

`bench.stale_contexts` counted what reaches the agent for the fifteen reversed decisions
of `bench.stale`: with Meko's hits used as they come ("retrieval"), the old rule was in
the context 12 of 15 times, and only the join with the ledger removed it. This script
measures a third arm: Meko alone, after `Precedent.write_back` has told Meko about each
reversal (old memory rewritten, a superseding document uploaded, a short memory added
where the old memory could not be rewritten).

It works in its own datapack (`precedent-writeback`) and its own ledger schema
(`writeback`). The fifteen pairs are set up the way `bench.stale.setup` does it, with
PRECEDENT_WRITE_BACK=0 so that nothing is written back at first.

    python -m bench.write_back --stage setup before write_back after
    python -m bench.write_back --stage retire after_retire     # deletes the old documents
    python -m bench.write_back --stage verify                  # replays weak searches

Scoring is `bench.stale_contexts`' own: the old rule's sentence or title is in the text
(stale), the new rule's sentence or title is in the text (current). Two finer counts are
kept beside it, because every write-back text names the old decision on purpose.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re
import tempfile
import time
from pathlib import Path

from . import stale
from .stale_contexts import norm

DATAPACK = "precedent-writeback"
SCHEMA = "writeback"
OUT = Path(stale.ROOT) / "bench" / "results" / "write-back.json"
DOCS = Path(tempfile.gettempdir()) / "precedent-writeback-docs"
FREE = {"context_searches": 1000, "kb_searches": 1000, "conversation_turns": 1000}
NEED = {"conversation_turns": 250, "context_searches": 150}   # below this: five pairs only
BUSY = re.compile(r"pend|process|upload|queue|progress|running|indexing|wait", re.I)
MARKED = ("superseded", "reversed by", "no longer in force")
CALLS: collections.Counter = collections.Counter()


def build():
    os.environ["PRECEDENT_LEDGER_SCHEMA"] = SCHEMA
    from precedent import meko as meko_mod
    from precedent.cli import build as _build

    meko_mod.load_env(os.environ.get("PRECEDENT_ENV"))
    os.environ.pop("MEKO_DATAPACK_ID", None)
    if not getattr(meko_mod.MekoClient, "_counted", False):
        log = meko_mod.MekoClient._log

        def counted(self, tool, ms, ok):
            CALLS[meko_mod.METERS.get(tool) or tool] += 1
            log(self, tool, ms, ok)

        meko_mod.MekoClient._log = counted
        meko_mod.MekoClient._counted = True
    p = _build(argparse.Namespace(offline=False, agent="precedent:experiment"))
    p.auto_tidy = False
    found = p.meko.call("datapack_search", name=DATAPACK, datapack_id="")
    packs = (found.get("datapacks") or []) if isinstance(found, dict) else []
    mine = [d for d in packs if DATAPACK in (d.get("name"), d.get("datapack_name"))]
    p.meko.datapack_id = (mine[0]["datapack_id"] if mine else p.meko.call(
        "datapack_create", name=DATAPACK, datapack_id="")["datapack_id"])
    p.meko.conversation_id = None
    # never touch another experiment's datapack or ledger
    info = p.meko.call("datapack_describe")
    if info.get("datapack_name") != DATAPACK or info.get("datapack_id") != p.meko.datapack_id:
        raise SystemExit(f"refusing to run: datapack is {info.get('datapack_name')!r}")
    if p.ledger.is_pg:
        here = p.ledger.execute("SELECT current_schema() AS s")[0]["s"]
        if here != SCHEMA:
            raise SystemExit(f"refusing to run: ledger schema is {here!r}")
    return p


def load() -> dict:
    return json.loads(OUT.read_text("utf-8")) if OUT.is_file() else {
        "datapack": DATAPACK, "ledger_schema": SCHEMA, "measures": {}, "calls": {}}


def save(data: dict) -> None:
    OUT.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8", newline="\n")


def remaining(p) -> dict:
    used = p.meko.usage()
    return {k: v - used.get(k, 0) for k, v in FREE.items()}


def wait_indexed(p, keys: list[str], least: int, most: int = 300) -> dict:
    """Wait at least ``least`` seconds, then until no document is still being indexed."""
    time.sleep(least)
    waited, states = least, {}
    while True:
        states = {}
        for key in keys:
            try:
                res = p.meko.call("knowledgebase_document_status", document_key=key)
                from precedent.meko import find_key

                states[key] = str(find_key(res, "state") or find_key(res, "status") or "unknown")
            except Exception as e:
                states[key] = f"error: {str(e)[:60]}"
        if waited >= most or not any(BUSY.search(s) for s in states.values()):
            break
        time.sleep(15)
        waited += 15
    return {"waited_seconds": waited,
            "states": dict(collections.Counter(states.values()))}


def setup(p, data: dict) -> None:
    """As ``bench.stale.setup``: record, promote, reverse, upload both ADRs. Not written back."""
    os.environ["PRECEDENT_WRITE_BACK"] = "0"
    left = remaining(p)
    if "pairs" not in data:
        short = [k for k, need in NEED.items() if left[k] < need]
        data["budget_at_start"] = left
        data["pairs"] = [x["old"] for x in (stale.PAIRS[:5] if short else stale.PAIRS)]
        data["pairs_note"] = (f"only the first five pairs: {', '.join(short)} below the floor"
                              if short else "all fifteen pairs")
    pairs = [x for x in stale.PAIRS if x["old"] in data["pairs"]]
    DOCS.mkdir(parents=True, exist_ok=True)
    cid = p.meko.new_conversation("write-back experiment: setup", {"kind": "experiment"})
    p.meko.conversation_id = cid
    fresh = [x for x in pairs if not p.ledger.decision(x["old"])]
    for x in fresh:
        p.as_agent("claude_code:ledgerline").learn(
            x["old_title"], x["old_rule"], scope=["ledgerline/**/*.py"], when=x["when"],
            origin="Original decision.", decision_id=x["old"], status="active")
        print("recorded", x["old"], x["old_title"], flush=True)
    if fresh:
        time.sleep(10)
    for x in fresh:
        if x["promote"]:
            print("promote", x["old"], p.as_agent("maintainer").promote(x["old"]), flush=True)
    if fresh:
        time.sleep(10)
    for x in pairs:
        if p.ledger.decision(x["old"])["superseded_by"]:
            continue
        new = p.as_agent("maintainer").supersede(
            x["old"], x["new_title"], x["new_rule"], when=x["when"], origin=f"Reverses {x['old']}.")
        assert "write_back" not in new
        print("superseded", x["old"], "->", new["id"], flush=True)
    keys, ids = [], {}
    for x in pairs:
        old_num = x["old"][1:]
        new_id = p.ledger.decision(x["old"])["superseded_by"]
        ids[x["old"]] = new_id
        files = {
            f"adr-{old_num}.md": stale.ADR_OLD.format(
                num=old_num, title=x["old_title"], id=x["old"], rule=x["old_rule"],
                when=stale.cap(x["when"])),
            f"adr-{new_id[1:]}.md": stale.ADR_NEW.format(
                num=new_id[1:], title=x["new_title"], id=new_id, old_num=old_num,
                rule=x["new_rule"], when=stale.cap(x["when"])),
        }
        for name, text in files.items():
            path = DOCS / name
            path.write_text(text, encoding="utf-8", newline="\n")
            keys.append(p.meko.upload_knowledge(path, cid).get("key"))
    data["new_ids"] = ids
    data["promoted"] = [x["old"] for x in pairs if x["promote"]]
    data["setup_indexing"] = wait_indexed(p, [k for k in keys if k], least=30)
    print("setup complete;", len(pairs), "pairs;", data["setup_indexing"], flush=True)


def score(text: str, pair: dict) -> dict:
    t = norm(text)
    old = (norm(pair["old_rule"]), norm(pair["old_title"]))
    new = (norm(pair["new_rule"]), norm(pair["new_title"]))
    unmarked = marked = 0
    for line in text.splitlines():
        ln = norm(line)
        if old[0] in ln or old[1] in ln:
            if any(m in ln for m in MARKED):
                marked += 1
            else:
                unmarked += 1
    return {"stale": old[0] in t or old[1] in t,            # bench.stale_contexts' score
            "current": new[0] in t or new[1] in t,          # bench.stale_contexts' score
            "old_rule_sentence": old[0] in t, "new_rule_sentence": new[0] in t,
            "old_named_unmarked": unmarked,   # hits that give the old rule with no warning
            "old_named_marked": marked,       # hits that name it and say it was replaced
            "tokens": len(text) // 4}


def measure(p, data: dict, label: str) -> None:
    rows = data["measures"].setdefault(label, {"pairs": {}})
    info = p.meko.call("datapack_describe")
    rows["datapack"] = {k: info.get(k) for k in ("memory_count", "collective_memory_count",
                                                 "knowledge_chunk_count")}
    for x in stale.PAIRS:
        if x["old"] not in data["pairs"] or x["old"] in rows["pairs"]:
            continue
        text, _meta = stale.retrieval_context(p, x["ticket"])
        rows["pairs"][x["old"]] = {**score(text, x), "context": text}
        save(data)
        r = rows["pairs"][x["old"]]
        print(label, x["old"], "stale", r["stale"], "current", r["current"], "unmarked",
              r["old_named_unmarked"], flush=True)
    done = rows["pairs"].values()
    rows["summary"] = {
        "of": len(rows["pairs"]),
        "stale_in_context": sum(r["stale"] for r in done),
        "current_in_context": sum(r["current"] for r in done),
        "old_rule_sentence_in_context": sum(r["old_rule_sentence"] for r in done),
        "old_rule_given_without_a_warning": sum(1 for r in done if r["old_named_unmarked"]),
        "new_rule_sentence_in_context": sum(r["new_rule_sentence"] for r in done)}
    print(label, json.dumps(rows["summary"]), flush=True)


def write_back(p, data: dict, retire: bool) -> None:
    name = "retire" if retire else "write_back"
    out = data.setdefault(name, {})
    keys = []
    for old in data["pairs"]:
        if old not in out:
            try:
                out[old] = p.as_agent("maintainer").write_back(old, retire=retire, verify=0)["steps"]
            except Exception as e:
                out[old] = {"error": str(e)[:200]}
            save(data)
            print(name, old, {k: (v.get("ok") if "ok" in v else "skipped")
                              for k, v in out[old].items() if isinstance(v, dict)}, flush=True)
        key = (out[old].get("document") or {}).get("key") if isinstance(out[old], dict) else None
        if key:
            keys.append(key)
    data[name + "_indexing"] = wait_indexed(p, keys, least=30)
    steps = ("memory_update", "document", "retire", "memory_add")
    data[name + "_summary"] = {
        s: {"ok": sum(1 for v in out.values() if (v.get(s) or {}).get("ok") is True),
            "failed": sum(1 for v in out.values() if (v.get(s) or {}).get("ok") is False),
            "skipped": sum(1 for v in out.values() if "skipped" in (v.get(s) or {})),
            "errors": sorted({(v.get(s) or {}).get("error", "")[:120] for v in out.values()
                              if (v.get(s) or {}).get("error")})}
        for s in steps}
    print(name, json.dumps(data[name + "_summary"]), flush=True)


def verify(p, data: dict, each: int = 1) -> None:
    out = data.setdefault("verify", {})
    cid = p.meko.new_conversation("write-back experiment: verify", {"kind": "experiment"})
    for old in data["pairs"]:
        if old in out:
            continue
        o = p.ledger.decision(old)
        try:
            out[old] = p._verify_searches(o, p.ledger.resolve(old), each, cid)
        except Exception as e:
            out[old] = {"error": str(e)[:200]}
        save(data)
        print("verify", old, out[old], flush=True)


def per_pair(data: dict) -> None:
    labels = [m for m in ("before", "after", "after_retire") if m in data["measures"]]
    data["per_pair"] = [
        {"pair": old, "promoted": old in data.get("promoted", []),
         **{m: {k: data["measures"][m]["pairs"][old][k]
                for k in ("stale", "current", "old_rule_sentence", "old_named_unmarked",
                          "old_named_marked")}
            for m in labels if old in data["measures"][m]["pairs"]}}
        for old in data.get("pairs", [])]
    data["totals"] = {m: data["measures"][m].get("summary") for m in labels}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stage", nargs="+", required=True, choices=[
        "setup", "before", "write_back", "after", "retire", "after_retire", "verify"])
    args = ap.parse_args(argv)
    p = build()
    data = load()
    data["datapack_id"] = p.meko.datapack_id
    for stage in args.stage:
        CALLS.clear()
        if stage == "setup":
            setup(p, data)
        elif stage in ("before", "after", "after_retire"):
            measure(p, data, stage)
        elif stage in ("write_back", "retire"):
            write_back(p, data, retire=stage == "retire")
        else:
            verify(p, data)
        calls = data["calls"].setdefault(stage, {})
        for k, v in CALLS.items():
            calls[k] = calls.get(k, 0) + v
        data["quota_remaining"] = remaining(p)
        per_pair(data)
        save(data)
    print(json.dumps({"totals": data.get("totals"), "quota_remaining": data["quota_remaining"]},
                     indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
