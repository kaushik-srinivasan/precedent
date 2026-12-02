"""Command line for Precedent.

    precedent init --name my-project      create the datapack, its Postgres and a project
    precedent doctor                      check Meko, the ledger and quotas
    precedent bootstrap <repo> [--apply]  propose decisions from ADRs, CONTRIBUTING and reviews
    precedent seed demo/standards         codify a project into the datapack
    precedent brief "task" [-f file]      precedent for a task (any agent, any tool)
    precedent review --base A --head B    review a change against team memory
    precedent learn --title .. --rule ..  record a decision from a session
    precedent promote D16                 maintainer: make it law, share with the team
    precedent supersede D08 --title ..    replace a decision
    precedent write-back D08              tell Meko itself that D08 was replaced
    precedent supersessions               the chain of reversals, as read from Meko
    precedent appeal D08 --reason ".."    a blocked agent says why its line is an exception
    precedent appeals [D08]               appeals on file (open ones by default)
    precedent amend D17 --accept|--reject maintainer: decide a proposed amendment
    precedent recall D08 [--tree DIR]     find the work done under a reversed decision
    precedent recall-ack [--agent ID]     an agent's work follows the new rule: stop its notice
    precedent explain D12                 one decision: source session, history, who broke it
    precedent gaps [--verify LOG_ID]      Meko self-learning: what agents could not find
    precedent tidy                        drop memories Meko extracted from ticket turns
    precedent stats                       SQL metrics from the Postgres ledger
    precedent rules-file demo/standards   the "stuff everything" baseline, for comparison
    precedent replay [--case backstage]   recorded cases, no key and no network (labelled replay)

Add ``--offline`` to any command to use the in-process fake instead of Meko
Cloud (state is kept in .precedent/offline.json and .precedent/ledger.db).
"""
from __future__ import annotations

import argparse
import json
import os
import pickle
import sys
from pathlib import Path

from . import checks
from .core import Precedent
from .ledger import Ledger
from .meko import MekoClient, MekoError, load_env

OFFLINE_STATE = Path(".precedent/offline.pickle")


def build(args) -> Precedent:
    load_env(os.environ.get("PRECEDENT_ENV"))
    agent = args.agent or os.environ.get("PRECEDENT_AGENT_ID", "precedent")
    if args.offline or os.environ.get("PRECEDENT_OFFLINE") == "1":
        from .fake_meko import FakeMeko

        state = pickle.loads(OFFLINE_STATE.read_bytes()) if OFFLINE_STATE.is_file() else None
        Path(".precedent").mkdir(exist_ok=True)
        meko = FakeMeko(agent, state)
        ledger = Ledger(".precedent/ledger.db")
    else:
        meko = MekoClient.from_env(agent_id=agent)
        ledger = Ledger.from_env()
    return Precedent(meko, ledger)


def save_offline(p: Precedent) -> None:
    if hasattr(p.meko, "s"):
        OFFLINE_STATE.parent.mkdir(exist_ok=True)
        OFFLINE_STATE.write_bytes(pickle.dumps(p.meko.s))


def emit(args, data, text: str) -> None:
    if args.json:
        print(json.dumps(data, indent=2, default=str))
    else:
        print(text)


def cmd_init(p: Precedent, args) -> int:
    """Provision everything in Meko: datapack, AMP Postgres for the ledger, project."""
    import urllib.request

    m = p.meko
    found = m.call("datapack_search", name=args.name, datapack_id="")
    packs = found.get("datapacks") if isinstance(found, dict) else None
    if packs:
        dp = packs[0]["datapack_id"]
        print(f"datapack        {args.name} exists ({dp})")
    else:
        dp = m.call("datapack_create", name=args.name, datapack_id="")["datapack_id"]
        print(f"datapack        created {args.name} ({dp})")
    m.datapack_id = dp
    env = {"MEKO_DATAPACK_ID": dp}
    if not args.no_postgres:
        clusters = m.call("amp_cluster_list")
        clusters = clusters if isinstance(clusters, list) else clusters.get("clusters", [])
        if clusters:
            print(f"postgres        cluster {clusters[0]['name']} exists; keeping AMP_* as configured")
        else:
            ip = args.allow_ip or urllib.request.urlopen(
                "https://api.ipify.org", timeout=20).read().decode().strip()
            budget = m.call("amp_core_budget")
            print(f"postgres        AMP budget {budget.get('used_cores')}/{budget.get('max_cores')} vCPU")
            c = m.call("amp_cluster_create", name="precedent-ledger", with_writer=True,
                       connectivity_mode="ingress_external", allowed_cidrs=[f"{ip}/32"])
            ep = m.call("amp_compute_list", cluster_id=c["id"],
                        branch_id=c["default_branch"]["branch_id"])[0]
            host, port = ep["address"].rsplit(":", 1)
            env.update(AMP_HOST=host, AMP_PORT=port, AMP_USER=ep.get("login_user") or "cloud_admin",
                       AMP_PASSWORD=c.get("cloud_admin_password", ""), AMP_CLUSTER_ID=c["id"])
            print(f"postgres        created cluster precedent-ledger at {host}:{port} "
                  f"(reachable from {ip} only; the password is written to {args.env}, shown once)")
    if args.project:
        owned = (m.call("project_list") or {}).get("owned", [])
        proj = next((x for x in owned if x.get("project_name") == args.project
                     or x.get("name") == args.project), None)
        if proj is None:
            proj = m.call("project_create", project_name=args.project,
                          description="Shared engineering memory for the team's coding agents",
                          folders=["team-precedent"])
        pid = proj.get("project_id") or proj.get("id")
        desc = m.call("project_describe", project_id=pid)
        from .meko import find_key

        folder_id = find_key(desc.get("folders", desc), "folder_id") or find_key(desc, "id")
        m.call("project_add_datapack", datapack_id=dp, folder_id=folder_id)
        print(f"project         {args.project} / team-precedent now holds the datapack")
    path = Path(args.env)
    have = path.read_text(encoding="utf-8") if path.is_file() else ""
    with path.open("a", encoding="utf-8") as fh:
        for k, v in env.items():
            if f"{k}=" not in have:
                fh.write(f"{k}={v}\n")
    print(f"wrote           {', '.join(env)} to {args.env}")
    return 0


def cmd_doctor(p: Precedent, args) -> int:
    print(f"agent id        {p.agent_id}")
    print(f"ledger          {p.ledger.backend}")
    try:
        info = p.meko.call("datapack_describe")
        print(f"meko datapack   {info.get('datapack_name')}  ({info.get('datapack_id')})")
        print(f"  memories {info.get('memory_count')}  collective {info.get('collective_memory_count')}"
              f"  knowledge chunks {info.get('knowledge_chunk_count')}")
    except MekoError as e:
        print(f"meko            FAILED: {e}")
        return 1
    rows = p.ledger.execute("SELECT COUNT(*) AS n FROM decisions")
    print(f"ledger rows     {rows[0]['n']} decisions")
    use = p.meko.usage()
    if use:
        print("metered calls   " + ", ".join(f"{k}={v}" for k, v in sorted(use.items())))
    return 0


def cmd_seed(p: Precedent, args) -> int:
    if args.reset:
        p.ledger.reset()
    res = p.seed(args.standards, include_learned=args.include_learned)
    print(f"seeded {res['decisions']} decisions and {res['documents']} documents")
    return 0


def cmd_brief(p: Precedent, args) -> int:
    task = " ".join(args.task) if args.task else sys.stdin.read()
    b = p.brief(task.strip(), files=args.file or None, limit=args.limit)
    footer = (f"\n<!-- precedent: {len(b.decision_ids)} decisions, {b.tokens} tokens "
              f"(full standards corpus: {b.baseline_tokens}), match {b.match_quality}, "
              f"trace {b.conversation_id} -->")
    if b.resolution:
        # which path gave each superseded hit its successor: the record in Meko, or the fallback
        footer += "\n<!-- precedent: " + "; ".join(
            f"{x['old']} -> {x['new']} resolved from "
            + ("the supersession record in Meko" if x["path"] == "meko"
               else "the Postgres index (fallback)") + f" ({x['source']})"
            for x in b.resolution) + " -->"
    emit(args, b.as_dict(), b.text + footer)
    return 0


def cmd_review(p: Precedent, args) -> int:
    old = checks.read_tree(args.base)
    new = checks.read_tree(args.head)
    judge = None
    if args.judge:
        from . import judge as judge_mod

        judge = judge_mod.make(args.judge, args.head)
    r = p.review(old, new, args.ref or Path(args.head).name, author_agent=args.author, judge=judge)
    emit(args, r.as_dict(), r.report + f"\nartifact {r.artifact_hash}\ntrace {r.conversation_id}")
    return 2 if r.verdict == "block" and args.strict else 0


def cmd_learn(p: Precedent, args) -> int:
    d = p.learn(args.title, args.rule, scope=args.scope, ban=args.ban, require=args.require,
                trigger=args.trigger, origin=args.origin or "", decision_id=args.id,
                when=args.when or "", status="active" if args.active else "proposed")
    emit(args, d, f"recorded {d['id']} ({d['status']}): {d['title']}\n"
                  f"memory {d['memory_id']}\ntrace {d['conversation_id']}")
    return 0


def cmd_recall_ack(p: Precedent, args) -> int:
    agent = args.ack_agent or p.agent_id
    n = p.recall_ack(agent, args.recall)
    emit(args, {"agent": agent, "recall": args.recall, "acknowledged": n},
         f"{n} recall notice(s) closed for {agent}" if n
         else f"no open recall notice for {agent}")
    return 0


def cmd_promote(p: Precedent, args) -> int:
    r = p.promote(args.decision)
    emit(args, r, f"{r['id']} is now active; promoted to collective memory: "
                  f"{r['collective_memory']}")
    return 0


def cmd_publish(p: Precedent, args) -> int:
    ok = p.publish(args.decision)
    emit(args, {"id": args.decision, "published": ok},
         f"{args.decision} {'published to' if ok else 'could not be published to'} shared knowledge")
    return 0 if ok else 1


def cmd_supersede(p: Precedent, args) -> int:
    d = p.supersede(args.decision, args.title, args.rule, ban=args.ban, require=args.require,
                    when=args.when or "", decision_id=args.id,
                    trigger=args.trigger, origin=args.origin or f"Supersedes {args.decision}.")
    counts = (d.get("recall") or {}).get("counts")
    emit(args, d, f"{args.decision} superseded by {d['id']}: {d['title']}"
         + (f"\nrecall: {counts['session']} sessions told, {counts['change']} changes to "
            f"look at (run: precedent recall {args.decision})" if counts else ""))
    return 0


def _steps_text(steps: dict) -> str:
    return "\n".join(
        f"  {name:<14}" + ("ok" if s.get("ok") else f"skipped: {s['skipped']}" if "skipped" in s
                           else f"FAILED: {s.get('error') or s.get('failed')}")
        for name, s in steps.items())


def cmd_write_back(p: Precedent, args) -> int:
    r = p.write_back(args.decision, retire=True if args.retire else None, verify=args.verify)
    emit(args, r, f"{r['old']} is superseded by {r['new']}; written back to Meko:\n"
                  + _steps_text(r["steps"]))
    return 0


def cmd_backfill_supersessions(p: Precedent, args) -> int:
    out = p.backfill_supersessions(dry_run=not args.write)
    calls = out["meko_calls"]
    print(f"{len(out['missing'])} reversal(s) with no supersession record written to Meko "
          f"({len(out['already_recorded'])} already recorded).")
    for x in out["missing"]:
        print(f"  {x['old']} -> {x['new']}" + ("  (collective: the record is promoted)"
                                               if x["collective"] else ""))
    print(f"Writing them takes {calls['total']} Meko calls ({calls['conversation_create']} "
          f"conversations, {calls['knowledgebase_upload_document']} documents, "
          f"{calls['memory_add']} memories, {calls['memory_promote']} promotions) and no "
          "conversation turn.")
    if out["dry_run"]:
        print("Dry run: nothing was written. Add --write to write the records.")
    else:
        bad = [w["old"] for w in out["written"]
               if not (w["steps"]["record_document"].get("ok")
                       and w["steps"]["record_memory"].get("ok"))]
        print(f"Wrote {len(out['written']) - len(bad)} record(s)."
              + (f" Failed: {', '.join(bad)}." if bad else ""))
        return 1 if bad else 0
    return 0


def cmd_supersessions(p: Precedent, args) -> int:
    rows = p.supersessions(search=not args.no_search)
    if not rows:
        emit(args, rows, "Meko holds no supersession record in this datapack.")
        return 0
    lines = [f"{len(rows)} supersession record(s), read from Meko "
             f"(datapack {getattr(p.meko, 'datapack_id', '')}):", ""]
    for r in rows:
        lines.append(f"{r['old']} -> {r['new']}   found in: {', '.join(r['sources'])}   "
                     + ("index agrees" if r["agrees_with_index"]
                        else f"index says {r['index'] or 'nothing'}"))
        lines.append(f"    {r['statement'][:300]}")
    emit(args, rows, "\n".join(lines))
    return 0


def cmd_appeal(p: Precedent, args) -> int:
    a = p.appeal(args.decision, args.reason, change_ref=args.ref or "", file=args.file or "",
                 line=args.line or 0, snippet=args.snippet or "")
    text = (f"appeal {a['id']} filed against {args.decision} "
            f"({a['open_appeals']} open, an amendment is proposed at {p.appeal_threshold()})")
    if a["amendment"]:
        text += (f"\namendment {a['amendment']} "
                 + ("is now proposed" if a["amendment_proposed_now"] else "is already proposed")
                 + f"; a maintainer runs: precedent amend {a['amendment']} --accept|--reject")
    emit(args, a, text)
    return 0


def cmd_appeals(p: Precedent, args) -> int:
    rows = p.appeals(args.decision, None if args.all else args.state)
    lines = [f"{len(rows)} appeal(s)" + (f" against {args.decision}" if args.decision else "")
             + ("" if args.all else f" in state {args.state}")]
    for r in rows:
        where = f"{r['file']}:{r['line']}" if r["file"] else "-"
        lines.append(f"  {r['decision_id']}  [{r['source']}, {r['state']}]  "
                     f"{r['change_ref'] or '-'}  {where}  by {r['agent']}\n      {r['reason']}")
    if args.decision:
        amendment = p._open_amendment(args.decision)
        if amendment:
            lines.append(f"amendment {amendment} is proposed and awaits a maintainer")
    emit(args, rows, "\n".join(lines))
    return 0


def cmd_amend(p: Precedent, args) -> int:
    r = p.resolve_amendment(args.proposal, accept=args.accept)
    emit(args, r, (f"{r['amends']} is superseded by {r['id']}; {r['appeals']} appeal(s) accepted\n"
                   f"rule: {r['rule']}" if r["accepted"] else
                   f"amendment {r['id']} rejected; {r['amends']} stands and {r['appeals']} "
                   f"appeal(s) were closed as rejected"))
    return 0


def cmd_recall(p: Precedent, args) -> int:
    changes = {}
    for spec in args.change or []:
        ref, sep, folder = spec.partition("=")
        if not sep or not ref or not folder:
            raise MekoError(f"--change expects REF=DIR, got {spec!r}")
        changes[ref] = checks.read_tree(folder)
    r = p.recall(args.decision, tree=checks.read_tree(args.tree) if args.tree else None,
                 changes=changes)
    emit(args, r, r["receipt"] + f"\nartifact {r['artifact_hash']}\ntrace {r['conversation_id']}")
    return 0


def cmd_gaps(p: Precedent, args) -> int:
    if args.verify:
        r = p.verify_gap(args.verify)
        emit(args, r, json.dumps(r, indent=2, default=str))
        return 0
    g = p.gaps(args.last)
    lines = [f"search quality: {json.dumps(g['quality'])}",
             f"by band: {json.dumps(g['breakdown'].get('by_band', {}))}",
             f"open fixes: {', '.join(g['open_fixes']) or 'none'}", "", "searches that fell short:"]
    for r in g["searches"]:
        if r.get("band") != "high":
            lines.append(f"  [{r.get('band'):>4}] {float(r.get('best_score') or 0):.2f}  "
                         f"{(r.get('prompt') or r.get('query') or '')[:90]}"
                         f"\n         reason: {r.get('reason')}  log_id: {r.get('id')}")
    emit(args, g, "\n".join(lines))
    return 0


def cmd_tidy(p: Precedent, args) -> int:
    r = p.tidy(dry_run=args.dry_run)
    emit(args, r, f"{r['seen']} memories: kept {r['kept']} decisions, "
                  f"{'would remove' if args.dry_run else 'removed'} "
                  f"{r['echoes'] if args.dry_run else r['removed']} extracted echoes")
    return 0


def cmd_ledger(p: Precedent, args) -> int:
    path = Path(args.file)
    if args.action == "export":
        rows = p.ledger.export_decisions()
        path.write_text(json.dumps(rows, indent=1, default=str) + "\n", encoding="utf-8",
                        newline="\n")
        print(f"exported {len(rows)} decisions from {p.ledger.backend} to {path}")
    else:
        n = p.ledger.import_decisions(json.loads(path.read_text(encoding="utf-8")))
        print(f"imported {n} decisions into {p.ledger.backend}")
    return 0


def cmd_bootstrap(p: Precedent, args) -> int:
    from . import bootstrap

    found = bootstrap.scan(args.repo, args.reviews, guide_limit=args.limit)
    kinds = {k: sum(1 for c in found if c.kind == k) for k in ("adr", "guide", "review")}
    if args.json and not args.apply:
        print(json.dumps([c.as_dict() for c in found], indent=2))
        return 0
    print(f"{len(found)} candidate decisions in {args.repo}: {kinds['adr']} from ADRs, "
          f"{kinds['guide']} from contributor documents, {kinds['review']} from review comments")
    if not args.apply:
        for c in found:
            link = (f"  supersedes ADR-{', ADR-'.join(map(str, c.supersedes))}" if c.supersedes else
                    f"  superseded by ADR-{c.superseded_by}" if c.superseded_by else "")
            print(f"  [{c.kind:<6} {c.status:<10}] {c.title[:64]}{link}\n"
                  f"      {c.rule[:110]}\n      from {c.origin}")
        print("nothing written; add --apply to record these as decisions (guide and review rules "
              "are recorded as proposals for a maintainer to promote)")
        return 0
    out = bootstrap.apply(p, args.repo, found)
    print(f"recorded {out['decisions']} decisions, {out['supersession_links']} supersession "
          f"links, {out['documents']} documents uploaded to the knowledge base")
    return 0


def cmd_explain(p: Precedent, args) -> int:
    x = p.explain(args.decision)
    emit(args, x, p.render_explain(x))
    return 0


def cmd_stats(p: Precedent, args) -> int:
    s = p.stats()
    lines = [f"ledger: {s['ledger_backend']}",
             "decisions: " + ", ".join(f"{r['status']}={r['n']}" for r in s["decisions"]),
             "tokens: " + json.dumps(s["tokens"]), "", "repeat mistakes (findings per decision):"]
    lines += [f"  {r['id']}  {r['findings']:>3} findings in {r['reviews_hit']} reviews, "
              f"{r['agents']} agent(s)  {r['title']}" for r in s["repeat_mistakes"]] or ["  none"]
    lines += ["", "agents:"]
    lines += [f"  {r['agent']}: {r['passed']}/{r['reviews']} reviews passed, "
              f"{r['findings']} findings" for r in s["agents"]] or ["  none"]
    res = s["supersessions_resolved"]
    lines += ["", f"superseded hits resolved: {res['meko']} from the supersession record in Meko, "
                  f"{res['postgres']} from the ledger fallback (the Postgres index)"]
    lines += [f"  {x['old']} -> {x['new']}: Meko {x['meko']}, fallback {x['postgres']}; last "
              f"{x['last_source']}" for x in res["links"]]
    emit(args, s, "\n".join(lines))
    return 0


def cmd_rules_file(p: Precedent, args) -> int:
    print(p.rules_file(args.standards))
    return 0


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="precedent", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--offline", action="store_true", help="use the in-process fake Meko")
    ap.add_argument("--agent", help="agent identity, e.g. claude_code:ledgerline")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("init")
    s.add_argument("--name", required=True, help="datapack name")
    s.add_argument("--project", help="also file the datapack into this Meko project")
    s.add_argument("--no-postgres", action="store_true", help="keep the ledger in SQLite")
    s.add_argument("--allow-ip", help="IP allowed to reach Postgres (default: this machine)")
    s.add_argument("--env", default=".env", help="file to append settings to")
    s.set_defaults(fn=cmd_init)

    sub.add_parser("doctor").set_defaults(fn=cmd_doctor)

    s = sub.add_parser("seed")
    s.add_argument("standards")
    s.add_argument("--reset", action="store_true", help="empty the ledger first")
    s.add_argument("--include-learned", action="store_true")
    s.set_defaults(fn=cmd_seed)

    s = sub.add_parser("brief")
    s.add_argument("task", nargs="*")
    s.add_argument("-f", "--file", action="append")
    s.add_argument("--limit", type=int, default=6)
    s.set_defaults(fn=cmd_brief)

    s = sub.add_parser("review")
    s.add_argument("--base", required=True, help="directory with the code before the change")
    s.add_argument("--head", required=True, help="directory with the code after the change")
    s.add_argument("--ref", help="name of the change, e.g. PR-42")
    s.add_argument("--author", default="unknown", help="agent that wrote the change")
    s.add_argument("--judge", help="model second opinion on flagged lines, e.g. gemini:gemini-3-flash-preview "
                                    "(free tier, GEMINI_API_KEY) or opencode:opencode/big-pickle")
    s.add_argument("--strict", action="store_true", help="exit 2 when the verdict is block")
    s.set_defaults(fn=cmd_review)

    for name, fn in (("learn", cmd_learn), ("supersede", cmd_supersede)):
        s = sub.add_parser(name)
        if name == "supersede":
            s.add_argument("decision")
        s.add_argument("--title", required=True)
        s.add_argument("--rule", required=True)
        s.add_argument("--scope", action="append")
        s.add_argument("--ban", action="append", help="regex that must not appear in added code")
        s.add_argument("--require", action="append", help="regex that must appear when it applies")
        s.add_argument("--trigger", help="regex that says when --require applies")
        s.add_argument("--origin", help="why: the review, incident or session it came from")
        s.add_argument("--when", help="situations it applies to, e.g. 'code sends a webhook'")
        s.add_argument("--active", action="store_true", help="skip the proposed state")
        s.add_argument("--id", help="decision id to use (default: next free)")
        s.set_defaults(fn=fn)

    s = sub.add_parser("recall", help="find the work done under a decision that was reversed")
    s.add_argument("decision", help="the old (reversed) decision id")
    s.add_argument("--tree", metavar="DIR", help="directory holding the main branch")
    s.add_argument("--change", action="append", metavar="REF=DIR",
                   help="an open change: its name and the directory holding its code")
    s.set_defaults(fn=cmd_recall)

    s = sub.add_parser("supersessions",
                       help="list the supersession chain as read from Meko (not the ledger)")
    s.add_argument("--no-search", action="store_true",
                   help="list memories only; skip the one knowledge-base search")
    s.set_defaults(fn=cmd_supersessions)
    s = sub.add_parser("backfill-supersessions",
                       help="write Meko's supersession record for older reversals (dry run "
                            "unless --write)")
    s.add_argument("--write", action="store_true", help="write the records (Meko calls)")
    s.set_defaults(fn=cmd_backfill_supersessions)
    s = sub.add_parser("write-back", help="tell Meko itself that a decision was replaced")
    s.add_argument("decision", help="the old (superseded) decision id")
    s.add_argument("--retire", action="store_true",
                   help="also DELETE the old decision's own knowledge-base documents (permanent)")
    s.add_argument("--verify", type=int, metavar="N",
                   help="replay up to N weak searches (each is a metered context search)")
    s.set_defaults(fn=cmd_write_back)

    s = sub.add_parser("appeal", help="say why a blocked line is a legitimate exception")
    s.add_argument("decision")
    s.add_argument("--reason", required=True)
    s.add_argument("--ref", help="name of the change, e.g. PR-42")
    s.add_argument("--file")
    s.add_argument("--line", type=int)
    s.add_argument("--snippet", help="the blocked line")
    s.set_defaults(fn=cmd_appeal)

    s = sub.add_parser("appeals", help="appeals on file")
    s.add_argument("decision", nargs="?")
    s.add_argument("--state", default="open", choices=["open", "accepted", "rejected"])
    s.add_argument("--all", action="store_true", help="every state")
    s.set_defaults(fn=cmd_appeals)

    s = sub.add_parser("amend", help="maintainer: accept or reject a proposed amendment")
    s.add_argument("proposal", help="the proposed amendment's decision id")
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--accept", action="store_true")
    g.add_argument("--reject", action="store_true")
    s.set_defaults(fn=cmd_amend)

    s = sub.add_parser("recall-ack", help="close an agent's recall notices: its work is fixed")
    s.add_argument("--agent", dest="ack_agent", help="agent to close them for (default: you)")
    s.add_argument("--recall", metavar="ID", help="one recall only (default: all of them)")
    s.set_defaults(fn=cmd_recall_ack)

    s = sub.add_parser("promote")
    s.add_argument("decision")
    s.set_defaults(fn=cmd_promote)

    s = sub.add_parser("publish", help="write a decision record to the shared knowledge base")
    s.add_argument("decision")
    s.set_defaults(fn=cmd_publish)

    s = sub.add_parser("gaps")
    s.add_argument("--last", default="14d")
    s.add_argument("--verify", metavar="LOG_ID")
    s.set_defaults(fn=cmd_gaps)

    s = sub.add_parser("tidy")
    s.add_argument("--dry-run", action="store_true")
    s.set_defaults(fn=cmd_tidy)

    s = sub.add_parser("ledger", help="snapshot the decisions for CI, or load a snapshot")
    s.add_argument("action", choices=["export", "import"])
    s.add_argument("file")
    s.set_defaults(fn=cmd_ledger)

    s = sub.add_parser("bootstrap", help="propose decisions from a repo's ADRs, guides and reviews")
    s.add_argument("repo")
    s.add_argument("--reviews", help="JSON file of pull-request review comments (GitHub API shape)")
    s.add_argument("--limit", type=int, default=40, help="most rules to take from guides")
    s.add_argument("--apply", action="store_true", help="write to Meko and the ledger")
    s.set_defaults(fn=cmd_bootstrap)

    s = sub.add_parser("explain", help="why a decision exists, who recorded it, who broke it")
    s.add_argument("decision")
    s.set_defaults(fn=cmd_explain)

    sub.add_parser("stats").set_defaults(fn=cmd_stats)

    sub.add_parser("replay", help="replay recorded cases with no key and no network")

    s = sub.add_parser("rules-file")
    s.add_argument("standards")
    s.set_defaults(fn=cmd_rules_file)
    return ap


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    raw = sys.argv[1:] if argv is None else list(argv)
    if raw[:1] == ["replay"]:   # recorded cases: no key, no network, no local state
        from . import replay

        return replay.main(raw[1:])
    args = parser().parse_args(argv)
    try:
        p = build(args)
        code = args.fn(p, args)
        save_offline(p)
        return code
    except MekoError as e:
        print(f"precedent: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
