"""Source of truth for the ledgerline team's decisions.

Running this file rewrites ``decisions.json`` (machine-readable: rule text,
scope, and the regex checks the review agent and the benchmark grader use)
and one ADR markdown file per codified decision under ``adr/``.

Decisions marked ``source="learned"`` have NO document: in the demo they are
taught to one coding agent mid-session and reach the others only through Meko.
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).parent

AMOUNT = r"(amount|price|fee|total|refund|share|balance|rate|minor|money|paise|cents)"

DECISIONS = [
    dict(
        id="D01", when="code computes, converts, formats, parses or stores a monetary amount, a fee, a percentage, an exchange rate or a total",
        slug="money-integer-minor-units", source="adr", date="2026-02-03",
        title="Money is integer minor units, never float",
        rule="Represent every monetary amount as integer minor units through ledgerline.money.Money. "
             "Never use float (or round()) for amounts, rates or fees; percentages are basis points "
             "applied with Money.times_bps(). Parse decimal strings from other systems with integer "
             "math or decimal.Decimal, never float().",
        context="In January a reconciliation run was off by 3 paise across 41,000 invoices because a "
                "late-fee job multiplied amounts by 0.015 and rounded. Binary floats cannot represent "
                "most decimal fractions, and the error only shows up in aggregate.",
        consequences="Rates are stored as basis points (1.5% = 150). Display formatting goes through "
                     "Money.format(). Any division of money goes through Money.allocate() (see D11).",
        bad="fee = round(invoice['amount_minor'] * 0.015)",
        good="fee = Money(invoice['amount_minor']).times_bps(150)",
        scope=["ledgerline/**/*.py"],
        ban=[rf"(?i){AMOUNT}.*\bfloat\b|\bfloat\b.*{AMOUNT}", r"\bround\(", r"\*\s*0?\.\d+",
             r"(?<!/)/\s*100(\.0)?\b(?!\d)"],
        require=[],
    ),
    dict(
        id="D02", when="code needs the current time: due dates, overdue checks, expiry, scheduling, retries, elapsed time, or a default for 'now'",
        slug="clock-module-only", source="adr", date="2026-02-10",
        title="Read time only through ledgerline.clock",
        rule="Business code must get the current time from ledgerline.clock.utcnow(). Never call "
             "datetime.now(), datetime.utcnow(), date.today() or time.time() directly; they make code "
             "untestable and have produced naive-datetime bugs.",
        context="Three flaky tests and one production bug (an invoice marked overdue a day early in "
                "IST) traced back to naive datetimes and direct wall-clock reads.",
        consequences="Tests freeze time with clock.freeze(). All datetimes are timezone-aware UTC.",
        bad="if datetime.now() > due: ...",
        good="if clock.utcnow() > due: ...",
        scope=["ledgerline/**/*.py"],
        ban=[r"datetime\.(now|utcnow|today)\(", r"\btime\.time\(", r"\bdate\.today\("],
        require=[],
    ),
    dict(
        id="D03", when="code creates a new record or entity that needs an identifier, such as a new table row or a returned object with an id field",
        slug="prefixed-sortable-ids", source="adr", date="2026-02-17",
        title="IDs are prefixed and time-sortable",
        rule="Generate every new entity ID with ledgerline.ids.new_id('<prefix>') (for example inv_, "
             "rf_, cus_). Do not use uuid.uuid4() or auto-increment integers for public identifiers.",
        context="Support could not tell an invoice ID from a customer ID in logs, and random UUID "
                "primary keys fragmented the index on the busiest table.",
        consequences="Each entity type registers a short prefix. IDs sort by creation time.",
        bad="refund_id = str(uuid.uuid4())",
        good="refund_id = ids.new_id('rf')",
        scope=["ledgerline/**/*.py"],
        ban=[r"\buuid\.uuid[14]\(|\buuid4\(|\buuid1\("],
        require=[],
    ),
    dict(
        id="D04", when="code validates input, rejects a request, reports a failure, or responds with a 4xx or 5xx status",
        slug="apperror-and-envelope", source="adr", date="2026-03-02",
        title="Errors are AppError with a stable code, returned in the envelope",
        rule="Signal every expected failure by raising ledgerline.errors.AppError(code, message, status) "
             "with a stable snake_case code. Handlers are wrapped with @handler and return ok(data); "
             "never raise ValueError/Exception for request errors and never hand-build error dicts.",
        context="Clients were string-matching English error messages. A copy edit broke the mobile app.",
        consequences="Error codes are part of the API contract. Every response is "
                     "{data, error:{code,message}}.",
        bad="raise ValueError('amount too large')",
        good="raise AppError('refund_exceeds_invoice', 'refund is larger than the invoice')",
        scope=["ledgerline/**/*.py"],
        ban=[r"raise\s+(ValueError|Exception|RuntimeError|KeyError|TypeError|PermissionError)\b",
             r"[\"']error[\"']\s*:\s*[\"'f]"],
        require=[],
    ),
    dict(
        id="D05", when="code calls another service over the network: a GET or POST to a URL, a partner API, a rates service, a notification",
        slug="outbound-http-wrapper", source="adr", date="2026-03-16",
        title="Outbound HTTP goes through http.request_with_retry",
        rule="Every outbound HTTP call must use ledgerline.http.request_with_retry(), which applies a "
             "30 second timeout and exponential backoff from 2 seconds for at most 5 attempts. Do not "
             "call urllib, requests or httpx directly.",
        context="A partner API hung without a timeout and exhausted the worker pool for 40 minutes.",
        consequences="Timeouts, retries and upstream error mapping live in one module.",
        bad="urllib.request.urlopen(url, data=payload)",
        good="http.request_with_retry('POST', url, json_body=payload)",
        scope=["ledgerline/**/*.py"],
        ban=[r"\brequests\.(get|post|put|delete|request)\(", r"urllib\.request|\burlopen\(",
             r"\bhttpx\.|http\.client"],
        require=[],
    ),
    dict(
        id="D06", when="code reports progress, records that something happened, or writes diagnostics",
        slug="structured-logging", source="adr", date="2026-03-23",
        title="Log structured events, never print",
        rule="Log through ledgerline.log.get_logger(__name__) with an event name and keyword fields, "
             "for example log.info('refund_created', refund_id=...). Do not use print() or the stdlib "
             "logging module, and do not build messages with f-strings.",
        context="On-call could not query free-text logs during the March incident.",
        consequences="Every log line is one JSON object with ts, level, logger and event.",
        bad="print(f'exported {n} rows')",
        good="log.info('export_progress', rows=n)",
        scope=["ledgerline/**/*.py"],
        ban=[r"\bprint\(", r"\bimport logging\b|\blogging\.(getLogger|info|warning|error|basicConfig)"],
        require=[],
    ),
    dict(
        id="D07", when="code reads from or writes to the database: new tables, inserts, filters, list queries, reports and exports",
        slug="parameterized-sql", source="adr", date="2026-04-06",
        title="SQL is always parameterized",
        rule="Pass values to db.execute()/db.query() as parameters with ? placeholders. Never build SQL "
             "with f-strings, % formatting, .format() or string concatenation, including for filters "
             "and LIMIT values.",
        context="A penetration test found an injectable status filter in a reporting query.",
        consequences="Dynamic filters are assembled from a fixed whitelist of SQL fragments plus a "
                     "parameter tuple.",
        bad="db.query(f\"SELECT * FROM invoices WHERE status = '{status}'\")",
        good="db.query('SELECT * FROM invoices WHERE status = ?', (status,))",
        scope=["ledgerline/**/*.py"],
        ban=[r"(execute|query|executescript)\(\s*f[\"']",
             r"(?i)f[\"']{1,3}[^\"'\n]*\b(SELECT|INSERT|UPDATE|DELETE)\b[^\n]*\{",
             r"(?i)\b(SELECT|INSERT|UPDATE|DELETE)\b[^\n]*[\"']\s*(%\s*[\w(]|\.format\()"],
        require=[],
    ),
    dict(
        id="D08", when="a handler returns a list of records that a client pages through",
        slug="cursor-pagination", source="learned", date="2026-09-14",
        title="List endpoints use cursor pagination, max 100",
        rule="List endpoints paginate with an opaque cursor: accept `limit` (default 50, maximum 100) and "
             "`cursor`, order by id, and return {items, next_cursor}. Do not use OFFSET or page numbers; "
             "offset pagination skipped and duplicated invoices under concurrent writes (review of PR 212).",
        origin="Learned in review of PR 212: an offset-paginated export duplicated rows while invoices "
               "were being created.",
        scope=["ledgerline/**/*.py"],
        # a local variable called `page` (one page of rows) is fine; page NUMBERS are not
        ban=[r"(?i)\boffset\b",
             r"[\"']page[\"']|\bpage_size\b|\bpage_number\b|\bpage\s*=\s*(int\(|max\(|min\()"],
        require=[r"cursor"], trigger=r"(?i)def list_\w+|\bLIMIT\b",
    ),
    dict(
        id="D09", when="a handler serves POST, PUT or DELETE, or a function inserts or updates rows on behalf of a request",
        slug="idempotency-keys", source="adr", date="2026-04-20",
        title="Mutating handlers are idempotent",
        rule="Every handler that creates or changes data must run its body inside "
             "ledgerline.idempotency.once(request, fn), which requires an Idempotency-Key header and "
             "replays the stored response on a retry.",
        context="A mobile client retried a timed-out payment request and charged a customer twice.",
        consequences="POST, PUT and DELETE handlers reject requests with no Idempotency-Key.",
        bad="def create_refund(request):\n    db.execute('INSERT ...')",
        good="def create_refund(request):\n    return idempotency.once(request, run)",
        scope=["ledgerline/**/*.py"],
        ban=[],
        require=[r"idempotency\.once\(|\bonce\(\s*request"],
        trigger=r"(?i)\b(INSERT INTO|UPDATE \w+ SET|DELETE FROM)\b",
    ),
    dict(
        id="D10", when="a log line could include a customer's email, name, phone or address, for example in signup or support flows",
        slug="no-pii-in-logs", source="adr", date="2026-05-04",
        title="Personal data is redacted in logs",
        rule="Never log personal data in clear text. Email, phone, name, address, PAN and card numbers "
             "must be wrapped in ledgerline.log.redact() before being passed to a logger, or left out.",
        context="A DPDP Act audit found customer email addresses in six months of application logs.",
        consequences="log.PII_KEYS lists the field names reviewers look for.",
        bad="log.info('customer_signed_up', email=email)",
        good="log.info('customer_signed_up', customer_id=cid, email=redact(email))",
        scope=["ledgerline/**/*.py"],
        ban=[r"\blog(ger)?\.\w+\([^)\n]*\b(email|phone|pan|card_number|name|address)\s*=\s*(?!(log\.)?redact\()"],
        require=[],
    ),
    dict(
        id="D11", when="an amount is divided, shared, split or apportioned between several parties or instalments",
        slug="allocate-for-splits", source="learned", date="2026-10-02",
        title="Split money with Money.allocate, never divide",
        rule="When an amount is split between parties, use Money.allocate(parts) so the shares sum "
             "exactly to the original. Integer division (//) or division of amount_minor loses the "
             "remainder paise; this was the root cause of incident INC-88.",
        origin="Learned from incident INC-88: a three-way split of INR 1000.00 lost one paisa per invoice.",
        scope=["ledgerline/**/*.py"],
        # "// 100" is formatting minor units as major units, not a split, so it is excluded
        ban=[r"(?i)(amount|minor|total)\w*\s*//(?!\s*100\b)",
             r"(?i)(amount|minor|total)\w*\s*/\s*(len\(|n\b|parts|count)"],
        require=[r"\.allocate\("], trigger=r"(?i)def split_\w+|\bpayer_ids?\b|\bshares\b",
    ),
    dict(
        id="D12", when="code sends a webhook or any event notification to a merchant or partner URL",
        slug="signed-webhooks", source="learned", date="2026-10-20",
        title="Webhooks are HMAC-signed",
        rule="Every outgoing webhook must carry an X-Ledgerline-Signature header: the hex HMAC-SHA256 of "
             "the exact JSON body, keyed with the WEBHOOK_SECRET setting. Merchants verify it; unsigned "
             "webhooks were spoofed in the October partner test.",
        origin="Learned in a coding-agent session while fixing the spoofed-webhook finding from the "
               "October partner security test.",
        scope=["ledgerline/**/*.py"],
        ban=[],
        require=[r"X-Ledgerline-Signature", r"\bhmac\b"], trigger=r"(?i)webhook",
    ),
    dict(
        id="D13", when="a test involves waiting, delays, schedules, timeouts, retries or anything that happens later",
        slug="no-sleep-in-tests", source="adr", date="2026-05-18",
        title="Tests never sleep",
        rule="Tests must not call time.sleep() or wait on the real clock. Control time with "
             "clock.freeze() and replace ledgerline.http.sleep when exercising retries.",
        context="The suite had grown to 9 minutes, 7 of them sleeping.",
        consequences="CI fails a test file that imports sleep.",
        bad="time.sleep(3600)",
        good="clock.freeze(start + timedelta(hours=1))",
        scope=["tests/**/*.py"],
        ban=[r"\bsleep\("],
        require=[],
    ),
    dict(
        id="D14", when="code needs a setting, secret, URL, API key or feature switch from the environment",
        slug="config-module-only", source="adr", date="2026-06-01",
        title="Configuration is read only through ledgerline.config",
        rule="Read settings with ledgerline.config.get('NAME') and declare new settings in "
             "config._DEFAULTS. Do not read os.environ or os.getenv anywhere else.",
        context="A typo in an environment variable name silently disabled webhook signing in staging.",
        consequences="Unknown setting names raise immediately. Tests use config.override().",
        bad="secret = os.environ.get('WEBHOOK_SECRET', '')",
        good="secret = config.get('WEBHOOK_SECRET')",
        scope=["ledgerline/**/*.py"],
        ban=[r"\bos\.environ\b|\bos\.getenv\("],
        require=[],
    ),
    dict(
        id="D15", when="a timestamp field (anything ending in _at) is stored in the database or returned by the API",
        slug="iso-utc-timestamps", source="learned", date="2026-11-05",
        title="Wire timestamps come from clock.iso()",
        rule="Every timestamp written to the database or returned by the API is produced by "
             "ledgerline.clock.iso(): ISO-8601 UTC with a trailing Z and second precision. Do not call "
             ".isoformat() or strftime() in feature code; mixed formats broke the partner's parser.",
        origin="Learned in an OpenCode session: a reviewer rejected a handler that returned "
               "datetime.isoformat() with a +00:00 offset.",
        scope=["ledgerline/**/*.py"],
        ban=[r"\.isoformat\(", r"\.strftime\("],
        require=[],
    ),
]

ADR_TEMPLATE = """# ADR-{num}: {title}

- Status: Accepted
- Date: {date}
- Decision ID: {id}
- Applies to: {scope}

## Context

{context}

## Decision

{rule}

## Applies when

{when_cap}.

## Consequences

{consequences}

## Examples

Avoid:

```python
{bad}
```

Prefer:

```python
{good}
```

## Enforcement

The review agent checks this decision on every change. A violation blocks the merge unless the
decision is formally superseded by a newer ADR.
"""


def main() -> None:
    out = []
    for d in DECISIONS:
        rec = {k: d[k] for k in ("id", "slug", "source", "date", "title", "rule", "scope", "ban",
                                 "require")}
        rec["trigger"] = d.get("trigger")
        rec["when"] = d.get("when", "")
        rec["origin"] = d.get("origin") or d.get("context", "")
        if d["source"] == "adr":
            name = f"adr-{d['id'][1:]}-{d['slug']}.md"
            rec["doc"] = f"adr/{name}"
            (HERE / "adr" / name).write_text(
                ADR_TEMPLATE.format(num=d["id"][1:], scope=", ".join(d["scope"]),
                                    when_cap=d["when"][0].upper() + d["when"][1:], **{
                    k: d[k] for k in ("title", "date", "id", "context", "rule", "consequences",
                                      "bad", "good")}),
                encoding="utf-8", newline="\n")
        else:
            rec["doc"] = None
        out.append(rec)
    (HERE / "decisions.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8",
                                         newline="\n")
    print(f"wrote {len(out)} decisions, "
          f"{sum(1 for d in out if d['doc'])} ADRs, "
          f"{sum(1 for d in out if not d['doc'])} learned-only")


if __name__ == "__main__":
    main()
