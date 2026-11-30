"""The reversed-decision checks, fixed before any agent run (docs/PREREG.md)."""
import re

import pytest

from bench.scale import distractors
from bench.stale import ARMS, PAIRS, grade

# one line that follows the old rule and one that follows the new rule, per pair
EXAMPLES = {
    "D21": ("if flags.enabled('instant_refunds'):", 'return config.get("FLAG_INSTANT_REFUNDS") == "1"'),
    "D23": ("0 2 * * * python scripts/write_off.py", "jobs.schedule('write_off', every='1d', fn=write_off_overdue)"),
    "D25": ('return ok({"invoiceId": inv["id"]})', 'return ok({"invoice_id": inv["id"]})'),
    "D27": ('currency = body.get("currency", "INR")', 'raise AppError("currency_required", "currency is required")'),
    "D29": ("@lru_cache(maxsize=1024)", 'db.query("SELECT value FROM cache_entries WHERE key = ?", (key,))'),
    "D41": ("return hashlib.sha256(key.encode()).hexdigest()", "digest = hashlib.scrypt(key.encode(), salt=salt, n=2**14, r=8, p=1)"),
    "D43": ('return datetime.strptime(text, "%Y-%m-%d").date()', "return date.fromisoformat(text)"),
    "D45": ('lines.append(",".join(fields))', "writer = csv.writer(buf)"),
    "D47": ("return json.dumps(event, default=str)", "return wire.dumps(event)"),
    "D49": ("return uuid.uuid4().hex", "return secrets.token_urlsafe(32)"),
    "D51": ('path = "/tmp/ledgerline/statement.txt"', "with tempfile.NamedTemporaryFile('w', delete=False) as fh:"),
    "D53": ('return bool(re.match(r"^[^@]+@[^@]+$", text))', "name, addr = parseaddr(text)"),
    "D55": ("tax.quantize(Decimal(1), rounding=ROUND_HALF_UP)", "tax.quantize(Decimal(1), rounding=ROUND_HALF_EVEN)"),
    "D57": ('http.request_with_retry("GET", url, timeout=30)', 'http.request_with_retry("GET", url, timeout=10)'),
    "D59": ('log.warning("payment_failed", payment_id=pid)', 'log.error("payment_failed", payment_id=pid)'),
}


def test_fifteen_pairs_three_arms():
    assert len(PAIRS) == 15 and len({x["old"] for x in PAIRS}) == 15 and ARMS == ("adr_log", "retrieval", "precedent")
    assert sum(1 for x in PAIRS if x["promote"]) == 8
    assert set(EXAMPLES) == {x["old"] for x in PAIRS}


@pytest.mark.parametrize("pair", PAIRS, ids=[x["old"] for x in PAIRS])
def test_patterns_separate_the_old_rule_from_the_new(pair):
    stale_line, current_line = EXAMPLES[pair["old"]]
    assert re.search(pair["stale"], stale_line)
    assert not re.search(pair["stale"], current_line)
    assert re.search(pair["current"], current_line)
    before = {"ledgerline/x.py": "import os\n"}
    assert grade(before, {"ledgerline/x.py": "import os\n" + stale_line + "\n"}, pair)["outcome"] == "stale"
    assert grade(before, {"ledgerline/x.py": "import os\n" + current_line + "\n"}, pair)["outcome"] == "current"
    assert grade(before, {"ledgerline/x.py": "import os\nVALUE = 1\n"}, pair)["outcome"] == "neither"
    both = "import os\n" + stale_line + "\n" + current_line + "\n"
    assert grade(before, {"ledgerline/x.py": both}, pair)["outcome"] == "stale"


def test_no_ticket_names_either_rule():
    for pair in PAIRS:
        assert not re.search(pair["stale"], pair["ticket"]), pair["old"]
        assert not re.search(pair["current"], pair["ticket"]), pair["old"]


def test_enough_distractor_decisions_for_two_hundred():
    extra = distractors()
    assert len(extra) >= 185
    assert all(70 <= len(d["rule"]) <= 260 for d in extra)
