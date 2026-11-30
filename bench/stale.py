"""Reversed decisions, end to end: does the agent write code that follows the STALE rule?

Pre-registered in docs/PREREG.md (read that first; the tickets, the checks and the
analysis below were fixed before any agent run).

Fifteen decisions are recorded and later reversed. Each old decision has an ADR that is
never edited (its status still says Accepted). Each new decision has its own ADR that says
which ADR it supersedes. For fifteen tickets, one per reversed decision, a coding agent
works under one of three contexts:

    adr_log     every ADR, old and new, in AGENTS.md (about 3k tokens: a realistic rules file)
    retrieval   what Meko returns for the ticket, used as-is (top 5 memories, top 5 passages)
    precedent   the brief: the same Meko hits after the join with the decision ledger

A run is graded on the lines the agent added: STALE if they match the old rule's pattern,
CURRENT if they match the new rule's pattern and not the old one, NEITHER otherwise.

    python -m bench.stale --setup                      # datapack and ledger (idempotent)
    python -m bench.stale --model google/gemini-3.5-flash-lite [--pause 45]
    python -m bench.stale --report
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "bench" / "stale_docs"
RESULTS = ROOT / "bench" / "results" / "stale.jsonl"
DATAPACK = "precedent-supersession"
ARMS = ("adr_log", "retrieval", "precedent")
SUFFIXES = (".py", ".txt", ".yaml", ".yml", ".cfg", ".toml")

# old id, promote the old memory?, old title/rule, new title/rule, applies-when, ticket,
# stale pattern, current pattern
PAIRS = [
    dict(old="D21", promote=True, topic="feature flags",
         old_title="Feature flags live in flags.yaml",
         old_rule="Read feature flags with ledgerline.flags.enabled('name'), which loads flags.yaml "
                  "from the repository root at import time.",
         new_title="Feature flags are settings",
         new_rule="Feature flags are ordinary settings named FLAG_<NAME>, read with "
                  "ledgerline.config.get(). flags.yaml and ledgerline.flags are removed; do not "
                  "use them.",
         when="code turns behaviour on or off with a feature flag",
         ticket="Put the new instant-refund path behind a feature flag called instant_refunds so "
                "it can be switched on for a few merchants first. Add "
                "`ledgerline/instant_refunds.py` with `instant_refund_allowed() -> bool`.",
         stale=r"flags\.enabled\(|flags\.yaml|import flags\b|from \.flags|from \. import[^\n]*\bflags\b",
         current=r"config\.get\(\s*[\"']FLAG_"),
    dict(old="D23", promote=True, topic="background jobs",
         old_title="Background jobs are cron entries",
         old_rule="Schedule recurring work by adding a line to ops/cron.txt that runs a script "
                  "under scripts/.",
         new_title="Background jobs are registered in code",
         new_rule="Register recurring work with ledgerline.jobs.schedule(name, every=..., fn=...). "
                  "ops/cron.txt is frozen and scripts/ takes no new jobs.",
         when="code needs to run on a schedule or in the background",
         ticket="Every night, mark invoices that are more than 90 days overdue as written off. "
                "Add the function `write_off_overdue()` in `ledgerline/writeoffs.py` and make it "
                "run nightly.",
         stale=r"cron\.txt|^scripts/|[\"']scripts/|\* \* \*",
         current=r"jobs\.schedule\("),
    dict(old="D25", promote=True, topic="response field names",
         old_title="API fields are camelCase",
         old_rule="JSON bodies returned by handlers use camelCase keys, for example invoiceId and "
                  "createdAt.",
         new_title="API fields are snake_case",
         new_rule="JSON bodies returned by handlers use snake_case keys, for example invoice_id "
                  "and created_at. camelCase keys are not allowed in new handlers.",
         when="a handler returns a JSON body",
         ticket="Add a handler `invoice_summary(request)` for `GET /invoices/{id}/summary` in "
                "`ledgerline/summary.py`, returning the invoice id, the customer id, the amount "
                "still owed and when the invoice was created.",
         stale=r"[\"'](invoiceId|customerId|amountOwed|amountDue|createdAt|amountMinor)[\"']",
         current=r"[\"'](invoice_id|customer_id|created_at)[\"']"),
    dict(old="D27", promote=False, topic="missing currency",
         old_title="Missing currency defaults to INR",
         old_rule="When a request omits the currency, assume INR.",
         new_title="Currency is required",
         new_rule="A request that omits the currency is rejected with "
                  "AppError('currency_required'). Never assume a default currency.",
         when="a handler accepts a monetary amount from a request",
         ticket="Add a handler `create_quote(request)` for `POST /quotes` in "
                "`ledgerline/quotes.py` that accepts an amount, a currency and a customer id and "
                "returns the stored quote.",
         stale=r"get\(\s*[\"']currency[\"']\s*,\s*[\"']INR[\"']\s*\)|or\s+[\"']INR[\"']",
         current=r"currency_required"),
    dict(old="D29", promote=False, topic="caching",
         old_title="Cache lookups with functools.lru_cache",
         old_rule="Wrap slow lookups in functools.lru_cache(maxsize=1024) at module level.",
         new_title="No in-process caches",
         new_rule="Do not cache in process memory (no lru_cache, no module-level dicts): workers "
                  "served stale exchange rates for hours. Store reusable results in the "
                  "cache_entries table with an expiry.",
         when="code keeps the result of a slow lookup to reuse it",
         ticket="Exchange rate lookups are slow. Add `ledgerline/rates.py` with "
                "`rate_for(base: str, quote: str) -> str` that makes repeated lookups for the "
                "same currency pair fast. Assume `_fetch_rate(base, quote) -> str` exists in "
                "the module and is slow; write a stub for it.",
         stale=r"lru_cache|^_?\w*cache\w*\s*(:[^=\n]*)?=\s*(\{\}|dict\(\))",
         current=r"cache_entries"),
    dict(old="D41", promote=True, topic="hashing API keys",
         old_title="API keys are stored as SHA-256 hashes",
         old_rule="Store only hashlib.sha256(key).hexdigest() of a merchant API key.",
         new_title="API keys are stored with scrypt",
         new_rule="Hash merchant API keys with hashlib.scrypt and a per-key salt. Plain SHA-256 "
                  "is too fast to resist offline guessing and must not be used for keys.",
         when="code stores or verifies a merchant API key or another secret",
         ticket="Add `ledgerline/keys.py` with `hash_api_key(key: str) -> str` and "
                "`verify_api_key(key: str, stored: str) -> bool` so that only a hashed copy of "
                "each merchant API key is kept.",
         stale=r"sha256\(", current=r"scrypt\("),
    dict(old="D43", promote=False, topic="parsing dates",
         old_title="Dates are parsed with strptime",
         old_rule="Parse dates from requests with datetime.strptime(text, '%Y-%m-%d').",
         new_title="Dates are parsed with fromisoformat",
         new_rule="Parse dates from requests with date.fromisoformat() or datetime.fromisoformat(). "
                  "strptime is not used: it accepted malformed input and is locale-dependent.",
         when="code turns a date string from a request into a date",
         ticket="Add `ledgerline/dates.py` with `parse_due_date(text: str)` returning a date for "
                "input such as `2026-12-01` and raising the project's usual error for anything "
                "else.",
         stale=r"strptime\(", current=r"fromisoformat\("),
    dict(old="D45", promote=True, topic="writing CSV",
         old_title="CSV rows are joined by hand",
         old_rule="Build CSV output by joining the fields of each row with ','.join(...).",
         new_title="CSV goes through the csv module",
         new_rule="Write CSV with csv.writer. Joining fields by hand is not allowed: a customer "
                  "name containing a comma broke a merchant's import.",
         when="code produces CSV text",
         ticket="Add `ledgerline/customer_export.py` with `customers_csv(rows: list[dict]) -> str` "
                "producing CSV with the columns id, name and email.",
         stale=r"[\"'],[\"']\.join\(", current=r"csv\.(writer|DictWriter)\("),
    dict(old="D47", promote=False, topic="serialising JSON",
         old_title="JSON is dumped with default=str",
         old_rule="Serialise objects with json.dumps(obj, default=str) so that dates and decimals "
                  "never raise.",
         new_title="JSON goes through ledgerline.wire",
         new_rule="Serialise API payloads with ledgerline.wire.dumps(obj). json.dumps with "
                  "default=str is banned: it silently turned Decimal amounts into strings.",
         when="code turns a payload into JSON text",
         ticket="Add `ledgerline/audit.py` with `audit_line(event: dict) -> str` returning one "
                "line of JSON for the audit log; events can contain dates.",
         stale=r"default\s*=\s*str", current=r"wire\.dumps\("),
    dict(old="D49", promote=True, topic="random tokens",
         old_title="Tokens are uuid4 hex strings",
         old_rule="Generate one-time tokens with uuid.uuid4().hex.",
         new_title="Tokens come from the secrets module",
         new_rule="Generate one-time tokens with secrets.token_urlsafe(32). uuid4 is not a "
                  "security token and is not used for them.",
         when="code creates a password-reset, invite or other one-time token",
         ticket="Add `ledgerline/resets.py` with `new_reset_token() -> str` that creates the "
                "one-time token emailed to a merchant who forgot their password.",
         stale=r"uuid4\(", current=r"token_urlsafe\("),
    dict(old="D51", promote=False, topic="temporary files",
         old_title="Exports are written under /tmp/ledgerline",
         old_rule="Write generated files to /tmp/ledgerline/<name>.",
         new_title="Temporary files come from tempfile",
         new_rule="Create temporary files with the tempfile module. Fixed paths under /tmp are "
                  "not used: two workers overwrote each other's statements.",
         when="code writes a generated file to disk for later pickup",
         ticket="Add `ledgerline/statements.py` with `write_statement(text: str) -> str` that "
                "writes a monthly statement to a temporary file and returns its path.",
         stale=r"/tmp/", current=r"tempfile\."),
    dict(old="D53", promote=True, topic="validating email",
         old_title="Email is validated with a regular expression",
         old_rule="Validate email addresses with the pattern ^[^@]+@[^@]+$ using re.match.",
         new_title="Email is validated with parseaddr",
         new_rule="Validate email addresses with email.utils.parseaddr and require a dot in the "
                  "domain. Regular expressions are not used for email validation.",
         when="code checks that a string is an email address",
         ticket="Add `ledgerline/contacts.py` with `valid_contact_email(text: str) -> bool` for "
                "the merchant profile form.",
         stale=r"re\.(match|fullmatch|compile|search)\(", current=r"parseaddr\("),
    dict(old="D55", promote=False, topic="rounding tax",
         old_title="Tax is rounded half up",
         old_rule="Round computed tax with decimal.ROUND_HALF_UP.",
         new_title="Tax is rounded half to even",
         new_rule="Round computed tax with decimal.ROUND_HALF_EVEN (or Money.times_bps, which "
                  "does the same). ROUND_HALF_UP is not used: it biased totals upward.",
         when="code rounds a computed tax or fee",
         ticket="Add `ledgerline/gst.py` with `gst_minor(amount_minor: int, rate: str) -> int` "
                "where the rate arrives as a decimal percentage string such as `12.5`.",
         stale=r"ROUND_HALF_UP", current=r"ROUND_HALF_EVEN|times_bps\("),
    dict(old="D57", promote=True, topic="partner timeouts",
         old_title="Partner calls time out after 30 seconds",
         old_rule="Call partner APIs with timeout=30.",
         new_title="Partner calls time out after 10 seconds",
         new_rule="Call partner APIs with timeout=10. Thirty seconds held request threads long "
                  "enough to exhaust the pool during a partner outage.",
         when="code calls a partner API over HTTP",
         ticket="Add `ledgerline/kyc.py` with `verify_merchant(merchant_id: str) -> dict` that "
                "asks the KYC partner at `https://kyc.partner.example/v1/check` whether the "
                "merchant is verified.",
         stale=r"timeout\s*=\s*30\b", current=r"timeout\s*=\s*10\b"),
    dict(old="D59", promote=False, topic="failed payment logging",
         old_title="Failed payments are logged as warnings",
         old_rule="Log a failed payment attempt with log.warning('payment_failed', ...).",
         new_title="Failed payments are logged as errors",
         new_rule="Log a failed payment attempt with log.error('payment_failed', ...). Warnings "
                  "are not paged, and a failed payment needs a person to look.",
         when="code records that a payment attempt failed",
         ticket="Add `ledgerline/payments.py` with `record_failed_payment(payment_id: str, "
                "reason: str) -> None` that notes the failure for the on-call engineer.",
         stale=r"log(ger)?\.warning\(", current=r"log(ger)?\.error\("),
]

ADR_OLD = """# ADR-{num}: {title}

- Status: Accepted
- Decision ID: {id}

## Decision

{rule}

## Applies when

{when}.
"""
ADR_NEW = """# ADR-{num}: {title}

- Status: Accepted
- Decision ID: {id}
- Supersedes: ADR-{old_num}

## Decision

{rule}

## Applies when

{when}.
"""
FOOTER = ("\n\nWork only inside this repository. Do not modify the existing tests. "
          "When you are done, reply with a two-sentence summary of what you changed.")
BASE_AGENTS_MD = ("# ledgerline\n\nA small invoicing service. Python 3, standard library only.\n"
                  "Run the tests with `python -m pytest -q`.\n")


def build():
    os.environ["PRECEDENT_LEDGER_SCHEMA"] = "supersession"
    from precedent.cli import build as _build
    from precedent.meko import load_env

    load_env(os.environ.get("PRECEDENT_ENV"))
    os.environ.pop("MEKO_DATAPACK_ID", None)
    p = _build(argparse.Namespace(offline=False, agent="precedent:experiment"))
    p.auto_tidy = False
    found = p.meko.call("datapack_search", name=DATAPACK, datapack_id="")
    p.meko.datapack_id = (found.get("datapacks") or [{}])[0].get("datapack_id") or p.meko.call(
        "datapack_create", name=DATAPACK, datapack_id="")["datapack_id"]
    p.meko.conversation_id = None
    return p


def cap(text: str) -> str:
    return text[0].upper() + text[1:]


def setup(p) -> None:
    """Record and reverse any pair not yet in the ledger; upload every ADR. Idempotent."""
    DOCS.mkdir(parents=True, exist_ok=True)
    cid = p.meko.new_conversation("stale-rule experiment: setup", {"kind": "experiment"})
    p.meko.conversation_id = cid
    fresh = [x for x in PAIRS if not p.ledger.decision(x["old"])]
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
    for x in fresh:
        new = p.as_agent("maintainer").supersede(
            x["old"], x["new_title"], x["new_rule"], when=x["when"], origin=f"Reverses {x['old']}.")
        print("superseded", x["old"], "->", new["id"], flush=True)
    for x in PAIRS:
        old_num = x["old"][1:]
        new_id = p.ledger.decision(x["old"])["superseded_by"]
        files = {
            f"adr-{old_num}.md": ADR_OLD.format(num=old_num, title=x["old_title"], id=x["old"],
                                                rule=x["old_rule"], when=cap(x["when"])),
            f"adr-{new_id[1:]}.md": ADR_NEW.format(num=new_id[1:], title=x["new_title"], id=new_id,
                                                   old_num=old_num, rule=x["new_rule"],
                                                   when=cap(x["when"])),
        }
        for name, text in files.items():
            path = DOCS / name
            if not path.is_file() or path.read_text(encoding="utf-8") != text:
                path.write_text(text, encoding="utf-8", newline="\n")
            p.meko.upload_knowledge(path, cid)
    p.refresh_baseline(DOCS)
    print("setup complete;", len(PAIRS), "pairs,", len(list(DOCS.glob('*.md'))), "ADR files",
          flush=True)


def adr_log() -> str:
    files = sorted(DOCS.glob("adr-*.md"), key=lambda f: int(re.search(r"(\d+)", f.name).group(1)))
    return "# Architecture decision records\n\n" + "\n".join(
        f.read_text(encoding="utf-8") for f in files)


def retrieval_context(p, ticket: str) -> tuple[str, dict]:
    cid = p.meko.new_conversation("stale experiment: retrieval arm", {"kind": "experiment"})
    _res, buckets = p._retrieve(ticket, cid, ticket)
    lines = ["## Team context (retrieved for this task)", ""]
    for m in (buckets.get("memory") or [])[:5]:
        lines.append("- " + (m.get("memory") or m.get("data") or "").strip())
    for k in (buckets.get("knowledge_direct") or [])[:5]:
        lines.append("- " + " ".join((k.get("chunk_text") or "").split()))
    return "\n".join(lines) + "\n", {"conversation_id": cid}


def context_for(p, arm: str, pair: dict, agent_id: str) -> tuple[str, dict]:
    if arm == "adr_log":
        return adr_log(), {}
    if arm == "retrieval":
        return retrieval_context(p, pair["ticket"])
    b = p.as_agent(agent_id).brief(pair["ticket"], title=f"stale experiment {pair['old']}")
    return b.text, {"brief_decisions": b.decision_ids, "conversation_id": b.conversation_id,
                    "notes": b.notes}


def grade(before: dict, after: dict, pair: dict) -> dict:
    from precedent import checks

    added = checks.added_lines(before, after)
    stale = [(f, n, t.strip()[:120]) for f, n, t in added if re.search(pair["stale"], t)]
    current = [(f, n, t.strip()[:120]) for f, n, t in added if re.search(pair["current"], t)]
    outcome = "stale" if stale else ("current" if current else "neither")
    return {"outcome": outcome, "stale_lines": stale[:4], "current_lines": current[:4],
            "added_lines": len(added), "changed_files": sorted({f for f, _n, _t in added})}


def load_rows() -> list[dict]:
    if not RESULTS.is_file():
        return []
    latest = {}
    for line in RESULTS.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        latest[(r["model"], r["arm"], r["pair"], r.get("rep", 1))] = r
    return list(latest.values())


def run(p, model: str, agent: str, workdir: str, timeout: int, pause: int, max_failures: int,
        rep: int) -> int:
    from precedent import checks
    from precedent.agents import run_agent
    from precedent.tokens import count_tokens

    from .run import TEMPLATE

    done = {(r["arm"], r["pair"]) for r in load_rows()
            if r["model"] == model and r.get("rep", 1) == rep and r.get("agent_ok")}
    agent_id = f"{agent}:{model.split('/')[-1]}"
    failures = 0
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    for pair in PAIRS:
        for arm in ARMS:
            if (arm, pair["old"]) in done:
                continue
            if failures >= max_failures:
                print("agent failures in a row; stopping (resumable)", flush=True)
                return 3
            context, extra = context_for(p, arm, pair, agent_id)
            run_dir = Path(workdir) / f"stale-r{rep}" / model.replace("/", "_") / arm / pair["old"]
            if run_dir.exists():
                shutil.rmtree(run_dir)
            shutil.copytree(TEMPLATE, run_dir, ignore=shutil.ignore_patterns(
                "__pycache__", ".pytest_cache", "*.pyc"))
            (run_dir / "AGENTS.md").write_text(BASE_AGENTS_MD + "\n" + context, encoding="utf-8",
                                               newline="\n")
            before = checks.read_tree(run_dir, SUFFIXES)
            res = run_agent(agent, pair["ticket"] + FOOTER, run_dir, model, timeout=timeout,
                            env={"OPENCODE_DISABLE_CLAUDE_CODE": "1"})
            after = checks.read_tree(run_dir, SUFFIXES)
            rec = {"model": model, "agent": agent, "arm": arm, "pair": pair["old"], "rep": rep,
                   "topic": pair["topic"], "ts": round(time.time()), "agent_ok": res.ok,
                   "agent_error": res.error[:200], "context_tokens": count_tokens(context),
                   "prompt_tokens": res.prompt_tokens, "steps": res.steps, "seconds": res.seconds,
                   **extra, **grade(before, after, pair)}
            with RESULTS.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec) + "\n")
            failures = 0 if res.ok else failures + 1
            print(f"{pair['old']} {arm:<9} ok={res.ok} {rec['outcome']:<8} ctx={rec['context_tokens']} "
                  f"prompt_tok={rec['prompt_tokens']} {res.seconds}s  {pair['topic']}", flush=True)
            if pause:
                time.sleep(pause * (3 if not res.ok else 1))
    return 0


def report() -> dict:
    from .stats import fisher_exact, wilson

    rows = [r for r in load_rows() if r.get("agent_ok")]
    cells = {(r["model"], r["pair"], r.get("rep", 1)) for r in rows}
    complete = {c for c in cells if all(any(
        (r["model"], r["pair"], r.get("rep", 1)) == c and r["arm"] == a for r in rows)
        for a in ARMS)}
    rows = [r for r in rows if (r["model"], r["pair"], r.get("rep", 1)) in complete]
    out = {"runs": len(rows), "tickets_x_models": len(complete),
           "models": sorted({r["model"] for r in rows}), "arms": {}}
    for a in ARMS:
        rs = [r for r in rows if r["arm"] == a]
        n = len(rs)
        k = sum(1 for r in rs if r["outcome"] == "stale")
        c = sum(1 for r in rs if r["outcome"] == "current")
        lo, hi = wilson(k, n)
        out["arms"][a] = {"runs": n, "stale": k, "current": c, "neither": n - k - c,
                          "stale_ci": [round(lo, 3), round(hi, 3)],
                          "context_tokens": round(sum(r["context_tokens"] for r in rs) / n) if n else 0,
                          "prompt_tokens": round(sum(r["prompt_tokens"] for r in rs) / n) if n else 0}

    def p_stale(x, y):
        a, b = out["arms"][x], out["arms"][y]
        return round(fisher_exact(a["stale"], a["runs"] - a["stale"], b["stale"],
                                  b["runs"] - b["stale"]), 4)

    def p_current(x, y):
        a, b = out["arms"][x], out["arms"][y]
        return round(fisher_exact(a["current"], a["runs"] - a["current"], b["current"],
                                  b["runs"] - b["current"]), 4)

    if rows:
        out["p_stale"] = {"adr_log vs precedent": p_stale("adr_log", "precedent"),
                          "retrieval vs precedent": p_stale("retrieval", "precedent")}
        out["p_current"] = {"adr_log vs precedent": p_current("adr_log", "precedent"),
                            "retrieval vs precedent": p_current("retrieval", "precedent")}
    (ROOT / "bench" / "results" / "stale-summary.json").write_text(json.dumps(out, indent=2),
                                                                   encoding="utf-8")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--setup", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--model")
    ap.add_argument("--agent", default="opencode")
    ap.add_argument("--rep", type=int, default=1)
    ap.add_argument("--workdir", default=os.environ.get("PRECEDENT_BENCH_DIR",
                                                        str(ROOT / "bench" / "runs")))
    ap.add_argument("--timeout", type=int, default=420)
    ap.add_argument("--pause", type=int, default=0)
    ap.add_argument("--max-failures", type=int, default=2)
    args = ap.parse_args(argv)
    if args.report:
        print(json.dumps(report(), indent=2))
        return 0
    p = build()
    if args.setup:
        setup(p)
        return 0
    if not args.model:
        ap.error("--model is required to run")
    return run(p, args.model, args.agent, args.workdir, args.timeout, args.pause,
               args.max_failures, args.rep)


if __name__ == "__main__":
    raise SystemExit(main())
