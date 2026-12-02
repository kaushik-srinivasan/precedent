"""Unit tests for Precedent against the in-process fake Meko and SQLite."""
import json

import pytest

from bench import reference
from bench.run import STANDARDS, TEMPLATE
from precedent import checks
from precedent.core import Precedent, memory_text
from precedent.fake_meko import FakeMeko
from precedent.ledger import Ledger
from precedent.meko import MekoError, _decode, find_key


@pytest.fixture()
def p():
    prec = Precedent(FakeMeko("seed"), Ledger(":memory:"))
    prec.seed(STANDARDS, log=lambda _m: None)
    return prec


# ------------------------------------------------------------------ client
def test_decode_peels_double_encoded_json():
    inner = json.dumps({"error": "conversation_id_required"})
    assert _decode({"content": [{"type": "text", "text": json.dumps(inner)}]}) == {
        "error": "conversation_id_required"}
    assert _decode({"structuredContent": {"result": inner}})["error"]
    assert _decode({"content": [{"type": "text", "text": "plain"}]}) == "plain"


def test_find_key_searches_nested_results():
    assert find_key({"results": [{"id": "abc"}]}, "id") == "abc"
    assert find_key({"a": [{"b": {"content_hash": "h"}}]}, "content_hash") == "h"
    assert find_key({"a": 1}, "missing") is None


# ------------------------------------------------------------------ checks
def test_sanitize_ignores_comments_and_docstrings():
    src = '"""print( datetime.now() )"""\nx = 1  # uuid.uuid4()\n'
    clean = checks.sanitize(src)
    assert "print(" not in clean and "uuid4" not in clean and "x = 1" in clean
    assert len(clean.splitlines()) == len(src.splitlines())


def test_only_added_lines_are_checked():
    old = {"ledgerline/a.py": "print('legacy')\n"}
    new = {"ledgerline/a.py": "print('legacy')\nvalue = 1\n"}
    assert [t for _p, _n, t in checks.added_lines(old, new)] == ["value = 1"]


def test_scope_limits_a_decision_to_its_paths():
    d = {"id": "D13", "scope": ["tests/**/*.py"], "ban": [r"\bsleep\("], "require": []}
    assert checks.check_decision(d, [("ledgerline/http.py", 1, "sleep(delay)")]) == []
    assert checks.check_decision(d, [("tests/test_x.py", 3, "time.sleep(1)")])[0].kind == "ban"


def test_require_only_fires_when_triggered():
    d = {"id": "D12", "scope": [], "ban": [], "require": ["X-Ledgerline-Signature"],
         "trigger": "(?i)webhook"}
    assert checks.check_decision(d, [("a.py", 1, "total = 1")]) == []
    hit = checks.check_decision(d, [("a.py", 1, "def send_webhook(): pass")])
    assert [f.kind for f in hit] == ["missing"]


def test_integer_floor_division_by_100_is_not_a_float_violation():
    d01 = next(d for d in json.loads((STANDARDS / "decisions.json").read_text()) if d["id"] == "D01")
    assert checks.check_decision(d01, [("ledgerline/x.py", 1, "major = minor // 100")]) == []
    assert checks.check_decision(d01, [("ledgerline/x.py", 1, "major = minor / 100")])


# ------------------------------------------------------------------ ledger
def test_supersession_chain_resolves_to_current_law():
    led = Ledger(":memory:")
    for i in (1, 2, 3):
        led.upsert_decision({"id": f"D0{i}", "title": f"t{i}", "rule": "r"})
    led.supersede("D01", "D02")
    led.supersede("D02", "D03")
    assert led.resolve("D01")["id"] == "D03"
    assert [d["id"] for d in led.decisions()] == ["D03"]
    assert led.next_decision_id() == "D04"


def test_hot_decisions_need_two_findings():
    led = Ledger(":memory:")
    led.upsert_decision({"id": "D01", "title": "t", "rule": "r"})
    for agent in ("a", "b"):
        led.insert("findings", {"id": agent, "review_id": "r" + agent, "decision_id": "D01",
                                "author_agent": agent, "kind": "ban", "file": "f", "line": 1,
                                "snippet": "s", "surfaced_by": "meko"})
    hot = led.hot_decisions()
    assert hot[0]["id"] == "D01" and hot[0]["violations"] == 2 and hot[0]["agents"] == 2


# -------------------------------------------------------------------- core
def test_seed_codifies_adrs_but_not_session_learnings(p):
    ids = [d["id"] for d in p.ledger.decisions()]
    assert len(ids) == 11 and "D08" not in ids and "D01" in ids
    assert len(p.meko.s["memories"]) == 11 and p.meko.s["chunks"]
    assert p.ledger.get_meta("baseline_tokens") > 1000


def test_brief_is_small_traced_and_recorded(p):
    b = p.as_agent("opencode:test").brief("Fetch an exchange rate over HTTP and convert money")
    assert "D05" in b.decision_ids or "D01" in b.decision_ids
    assert 0 < b.tokens < b.baseline_tokens / 5
    conv = p.meko.s["conversations"][b.conversation_id]
    assert conv["agent_id"] == "opencode:test"
    assert conv["messages"][0]["reasoning"].startswith("Meko context_search")
    assert p.ledger.token_summary()["briefs"] == 1


def test_decision_learned_by_one_agent_reaches_another(p):
    claude = p.as_agent("claude_code:ledgerline")
    d = claude.learn("Webhooks are HMAC-signed",
                     "Every outgoing webhook must carry an X-Ledgerline-Signature header with an "
                     "HMAC-SHA256 of the body.", require=["X-Ledgerline-Signature"],
                     trigger="(?i)webhook", origin="October partner security test")
    assert d["id"] == "D15" and d["status"] == "proposed"
    b = p.as_agent("opencode:ledgerline").brief("Send a webhook when an invoice is paid")
    assert "D15" in b.decision_ids and "[proposed]" in b.text
    assert p.promote("D15")["collective_memory"] is True
    assert p.ledger.decision("D15")["status"] == "active"
    # once promoted the memory lives in the knowledge base; the brief must still find it
    after = p.as_agent("codex:ledgerline").brief("Send a webhook when an invoice is paid")
    assert "D15" in after.decision_ids and "[proposed]" not in after.text
    assert "knowledgebase_search" in p.meko.s["calls"]


def test_superseded_decision_never_reaches_a_brief(p):
    new = p.supersede("D06", "Log with OpenTelemetry events",
                      "Emit logs as OpenTelemetry events through ledgerline.log.")
    b = p.brief("Add structured logging to the export job, never print")
    assert "D06" not in b.decision_ids
    assert new["id"] in b.decision_ids or not b.decision_ids
    old_memory = p.meko.s["memories"][p.ledger.decision("D06")["memory_id"]]["memory"]
    assert "SUPERSEDED by " + new["id"] in old_memory


def test_review_blocks_a_careless_change_and_stores_the_trail(p):
    old = checks.read_tree(TEMPLATE)
    new = dict(old, **{"ledgerline/webhooks.py": reference.CARELESS_T03})
    r = p.as_agent("precedent:reviewer").review(old, new, "PR-7", author_agent="opencode:x")
    violated = {f["decision_id"] for f in r.findings}
    assert r.verdict == "block" and {"D02", "D05", "D06", "D14"} <= violated
    assert r.artifact_hash in p.meko.s["artifacts"]
    assert b"PR-7" in p.meko.s["artifacts"][r.artifact_hash]["content"]
    assert p.ledger.execute("SELECT COUNT(*) AS n FROM findings")[0]["n"] == len(r.findings)
    card = p.ledger.agent_scorecard()
    assert card[0]["agent"] == "opencode:x" and card[0]["passed"] == 0


def test_review_passes_a_compliant_change(p):
    old = checks.read_tree(TEMPLATE)
    new = reference.apply("T06", old)
    r = p.review(old, new, "PR-8", author_agent="claude_code:x")
    assert r.verdict == "pass" and r.findings == []


def test_repeat_offenders_are_added_only_when_they_nearly_made_the_cut(p):
    task = "Log structured events when a setting or secret is read from the environment"
    ranked = [d for d, _w in p._rank_hits(p._retrieve(task, p.meko.new_conversation("t"), task)[1])[0]]
    runner_up = ranked[1]
    for agent in ("a", "b"):
        p.ledger.insert("findings", {"id": "f" + agent, "review_id": "r" + agent,
                                     "decision_id": runner_up, "author_agent": agent,
                                     "kind": "ban", "file": "f", "line": 1, "snippet": "s",
                                     "surfaced_by": "meko"})
    b = p.brief(task, files=["ledgerline/retries.py"], limit=1)
    assert b.decision_ids == [ranked[0], runner_up]
    assert any("repeat offender" in n for n in b.notes)
    unrelated = p.brief("Split an amount evenly between several payers", limit=1)
    assert runner_up not in unrelated.decision_ids


def test_llm_judge_findings_are_merged_and_garbage_is_ignored(p):
    old = checks.read_tree(TEMPLATE)
    new = dict(old, **{"ledgerline/x.py": "def send_webhook(url):\n    return url\n"})
    judge = lambda prompt: 'noise [{"decision_id": "D05", "file": "ledgerline/x.py", "line": 1, "quote": "x"}]'  # noqa: E731
    r = p.review(old, new, "PR-9", judge=judge)
    assert all(f["kind"] in ("llm", "ban", "missing") for f in r.findings)
    assert p.review(old, new, "PR-10", judge=lambda _p: "not json").verdict in ("pass", "block")


def test_gap_is_closed_by_adding_context(p):
    b = p.brief("What is the data retention period for exported CSV reports?")
    assert b.match_quality in ("low", "mid")
    gaps = p.gaps()
    row = next(r for r in gaps["searches"] if "retention" in r["query"])
    p.learn("Exported reports are retained for 30 days",
            "Exported CSV reports have a data retention period of 30 days, then they are deleted.")
    assert p.verify_gap(row["id"])["outcome"] == "improved"


def test_trace_run_records_real_token_usage(p):
    b = p.brief("anything about money")
    p.trace_run(b.conversation_id, "prompt", {"agent": "opencode", "model": "m", "text": "done",
                                              "prompt_tokens": 1234, "output_tokens": 56,
                                              "steps": 3, "seconds": 9.5})
    usage = p.meko.s["conversations"][b.conversation_id]["token_usage"]
    assert usage == [{"name": "LLM Response", "input_tokens": 1234, "output_tokens": 56,
                      "model": "m"}]


def test_rules_file_contains_everything(p):
    p.learn("A learned rule", "Learned rule text.")
    text = p.rules_file(STANDARDS)
    assert "ADR-01" in text and "Learned rule text." in text


def test_memory_text_is_one_fact_with_id_and_scope():
    t = memory_text({"id": "D99", "title": "T", "rule": "R.", "scope": ["a/*.py"]})
    assert t == "Decision D99 (active): T. R. Applies to: a/*.py."
    t = memory_text({"id": "D99", "title": "T", "rule": "R.", "scope": [], "when": "code does x."})
    assert t.endswith("R. Applies when code does x. Applies to: the whole repository.")


def test_unknown_decision_is_an_error(p):
    with pytest.raises(MekoError):
        p.promote("D77")


def test_tidy_removes_extracted_echoes_but_never_a_decision(p):
    p.meko.extract_echoes = True
    p.auto_tidy = False
    for i in range(12):
        p.brief(f"Add an endpoint number {i} that stores a customer record")
    echoes = [m for m in p.meko.s["memories"].values() if m["memory"].startswith("User requests")]
    assert len(echoes) == 12
    assert p.tidy(dry_run=True)["echoes"] == 12 and len(p.meko.s["memories"]) == 23
    done = p.tidy()
    assert done == {"seen": 23, "kept": 11, "echoes": 12, "removed": 12}
    assert all("Decision D" in m["memory"] for m in p.meko.s["memories"].values())


def test_brief_tidies_on_its_own_when_echoes_crowd_out_decisions(p):
    p.meko.extract_echoes = True
    notes = []
    for _ in range(30):
        notes += p.brief("Add an endpoint that stores a customer record in the database").notes
    assert any("crowded" in n for n in notes)
    echoes = sum(1 for m in p.meko.s["memories"].values()
                 if m["memory"].startswith("User requests"))
    assert echoes < 30 and len(p.ledger.execute("SELECT id FROM events WHERE kind = 'tidied'")) >= 1


def test_formatting_minor_units_is_not_a_split():
    d11 = next(d for d in json.loads((STANDARDS / "decisions.json").read_text()) if d["id"] == "D11")
    fmt = [("ledgerline/reports.py", 1, 'return f"{amount_minor // 100}.{amount_minor % 100:02d}"')]
    assert checks.check_decision(d11, fmt) == []
    split = [("ledgerline/splits.py", 1, "share = amount_minor // len(payer_ids)")]
    assert {f.kind for f in checks.check_decision(d11, split)} == {"ban", "missing"}


def test_promotion_publishes_a_record_every_member_can_search(p):
    d = p.as_agent("claude_code:x").learn(
        "Email goes through the mailer", "Send every email with ledgerline.mailer.send().",
        ban=["smtplib"], when="code sends an email")
    out = p.promote(d["id"])
    assert out["published"] is True
    record = [c for c in p.meko.s["chunks"] if f"Decision ID: {d['id']}" in c["chunk_text"]
              or f"Decision {d['id']}:" in c["chunk_text"]]
    assert record and not any(c.get("promoted") for c in record[:1])
    assert p.ledger.execute("SELECT COUNT(*) AS n FROM events WHERE kind = 'published'")[0]["n"] == 1


def test_ledger_full_text_fills_a_brief_when_meko_returns_nothing(p):
    p.learn("Email goes through the mailer", "Send every email with ledgerline.mailer.send().",
            when="code sends an email to a customer")
    teammate = Precedent(FakeMeko("cursor:x"), p.ledger)   # a different account: empty memory
    b = teammate.brief("Email the customer a receipt when an invoice is paid")
    assert "D15" in b.decision_ids
    assert any("ledger full-text" in n for n in b.notes)
    assert p.ledger.lexical("zzz qqq") == []


def test_ledger_full_text_still_matches_when_a_hook_sends_its_whole_prompt(p):
    """Experiment 7: the hook and the Aider command send the whole prompt (a path, the ticket
    and boilerplate). Postgres divides an OR query's ts_rank by the number of query words, so
    the old fixed floor of 0.02 was out of reach and the fallback added nothing to a short
    brief. The floor now scales with the query, and the words are kept in the order they
    appear, not cut alphabetically. Postgres itself is not run here: its rows are stubbed."""
    led = p.ledger
    assert Ledger.lexical_floor(3) == Ledger.lexical_floor(5) == pytest.approx(0.02)   # as before
    assert Ledger.lexical_floor(40) == pytest.approx(0.0025)
    p.learn("Currency is required", "A request that omits the currency is rejected with "
            "AppError('currency_required').", when="a handler accepts an amount and a currency")
    prompt = ("You are a coding agent working in the repository at D:/work/run1/"
              "aider-gemini_gemini_3_1_flash_lite/precedent/D27/ledgerline-payouts.\n\n"
              "Ticket: Add a handler `create_quote(request)` for `POST /quotes` in "
              "`ledgerline/quotes.py` that accepts an amount, a currency and a customer id and "
              "returns the stored quote.\n\nAdd only the file the ticket names: "
              "`ledgerline/quotes.py`. Work only inside this repository. Do not modify existing "
              "files or tests. When you are done, reply with one line: the file you added.\n")
    assert "D15" in [r["id"] for r in led.lexical(prompt)]          # SQLite: word overlap
    seen = {}

    def execute(sql, params=()):
        seen["query"] = params[0]
        n = len(params[0].split(" | "))
        # what ts_rank returns for two matching words of an OR query of n words
        return [{"id": "D15", "rank": 2 * 0.0608 / n}, {"id": "D01", "rank": 0.0}]

    led.is_pg, led.execute = True, execute
    try:
        rows = led.lexical(prompt)
    finally:
        del led.execute
        led.is_pg = False
    words = seen["query"].split(" | ")
    assert len(words) > 30 and 2 * 0.0608 / len(words) < 0.02       # the old floor dropped it
    assert [r["id"] for r in rows] == ["D15"]
    assert {"currency", "amount", "quote"} <= set(words)             # the ticket's words are in
    assert words.index("coding") < words.index("ticket") < words.index("currency")


def test_explain_answers_why_in_one_screen(p):
    claude = p.as_agent("claude_code:ledgerline")
    d = claude.learn("Webhooks are HMAC-signed", "Every outgoing webhook carries a signature.",
                     require=["X-Ledgerline-Signature"], trigger="(?i)webhook",
                     origin="October partner security test")
    old = checks.read_tree(TEMPLATE)
    new = dict(old, **{"ledgerline/webhooks.py": "def send_webhook(u):\n    return u\n"})
    p.review(old, new, "PR-101", author_agent="opencode:x")
    p.as_agent("opencode:x").brief("Send a webhook when an invoice is paid")
    p.promote(d["id"])
    x = p.explain(d["id"])
    assert x["recorded_by"] == "claude_code:ledgerline" and x["status"] == "active"
    assert x["source_trace"].endswith(d["conversation_id"])
    assert x["broken_by"][0]["agent"] == "opencode:x" and x["recent_findings"][0]["change"] == "PR-101"
    assert [h["event"] for h in x["history"]][:2] == ["learned", "published"] or "promoted" in [
        h["event"] for h in x["history"]]
    text = p.render_explain(x)
    assert "Why          October partner security test" in text and "PR-101" in text
    newer = p.supersede(d["id"], "Webhooks are signed with Ed25519", "Sign webhooks with Ed25519.")
    assert p.explain(d["id"])["law_today"] == newer["id"]
    assert p.explain(newer["id"])["replaces"] == [d["id"]]
