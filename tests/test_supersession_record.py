"""The supersession record is stored in Meko and read back from Meko.

A reversal writes "Supersession record: <old> -> <new>" into Meko as a knowledge document
and as an added memory (promoted when the old decision was collective). ``brief`` and
``review`` resolve a hit on a superseded decision from that record; the Postgres index's
``superseded_by`` column is the fallback, and the trace says which path was used.
"""
import json

from precedent import cli
from precedent.core import RECORD_RX, Precedent
from precedent.fake_meko import FakeMeko
from precedent.ledger import Ledger

OLD_RULE = "Store only hashlib.sha256(key).hexdigest() of a key."
NEW_RULE = "Hash merchant API keys with hashlib.scrypt."
TASK = "Add ledgerline/keys.py that stores a merchant API key hash"
MARK = "Supersession record: K01 -> K02"


def _p(promote=False):
    p = Precedent(FakeMeko("maintainer"), Ledger(":memory:"))
    p.learn("API keys are stored as SHA-256 hashes", OLD_RULE, scope=["ledgerline/*.py"],
            decision_id="K01", status="active", when="code stores a merchant API key")
    if promote:
        p.promote("K01")
    return p


def _reverse(p):
    return p.as_agent("security-lead").supersede(
        "K01", "API keys are stored with scrypt", NEW_RULE, decision_id="K02",
        when="code stores a merchant API key", ban=[r"hashlib\.sha256"],
        origin="SHA-256 is too fast to resist offline guessing.")


def _wipe_records(p):
    """Remove every supersession record from the fake Meko: what a store looked like before
    this feature, or after someone deleted the records."""
    s = p.meko.s
    s["memories"] = {k: m for k, m in s["memories"].items() if MARK not in m["memory"]}
    s["promoted"] = {k: m for k, m in s["promoted"].items() if MARK not in m["memory"]}
    s["chunks"] = [c for c in s["chunks"] if MARK not in c["chunk_text"]]
    p._chain.clear()


def test_a_reversal_writes_the_record_into_meko_as_a_document_and_an_added_memory():
    p = _p()
    steps = _reverse(p)["write_back"]["steps"]
    assert steps["record_document"]["ok"] and steps["record_memory"]["ok"]
    assert steps["record_document"]["file"] == "supersession-record-k01-to-k02.md"
    assert "skipped" in steps["record_promote"]            # K01 was never collective
    mem = p.meko.s["memories"][steps["record_memory"]["memory_id"]]
    assert mem["memory"].startswith(MARK + ". Decision K01")
    for part in (OLD_RULE, NEW_RULE, "SHA-256 is too fast", "Reversed by security-lead on 20"):
        assert part in mem["memory"]
    assert mem["metadata"] == {"decision_id": "K02", "kind": "supersession", "old_id": "K01",
                               "new_id": "K02"}
    chunks = [c["chunk_text"] for c in p.meko.s["chunks"] if "supersession-record-k01" in c["key"]]
    assert chunks and all(MARK in c for c in chunks)
    text = "\n".join(chunks)
    assert OLD_RULE in text and NEW_RULE in text and "Reversed by: security-lead" in text
    ev = p.ledger.execute("SELECT detail FROM events WHERE kind = 'written_back'")
    detail = json.loads(ev[0]["detail"])
    assert detail["record_document"] and detail["record_memory"]
    assert detail["record_memory_id"] == steps["record_memory"]["memory_id"]
    # the reasoning turn of the reversal is in Meko too: the new decision's own conversation
    conv = p.meko.s["conversations"][p.ledger.execute(
        "SELECT detail FROM events WHERE kind = 'trace' AND ref = 'K02'")[0]["detail"]]
    assert "SHA-256 is too fast" in conv["messages"][0]["reasoning"]


def test_the_record_of_a_collective_decision_is_an_added_memory_that_is_promoted():
    p = _p(promote=True)
    old_mem = p.ledger.decision("K01")["memory_id"]
    before = p.meko.s["promoted"][old_mem]["memory"]
    steps = _reverse(p)["write_back"]["steps"]
    assert steps["memory_update"]["ok"] is False           # a promoted memory cannot be edited
    assert steps["record_memory"]["ok"] and steps["record_promote"]["ok"]
    rec = steps["record_promote"]["memory_id"]
    assert rec != old_mem and rec in p.meko.s["promoted"]
    assert p.meko.s["promoted"][rec]["memory"].startswith(MARK)
    assert p.meko.s["promoted"][old_mem]["memory"] == before      # added, never an edit


def test_writing_back_twice_adds_the_record_once():
    p = _p()
    _reverse(p)
    again = p.write_back("K01")["steps"]
    assert "skipped" in again["record_memory"] and "skipped" in again["record_promote"]
    assert again["record_document"]["already_uploaded"]
    assert sum(MARK in m["memory"] for m in p.meko.s["memories"].values()) == 1


def test_brief_resolves_a_superseded_hit_from_the_record_in_meko():
    p = _p()
    _reverse(p)
    b = p.as_agent("opencode:x").brief(TASK)
    assert "K02" in b.decision_ids and "K01" not in b.decision_ids
    link = next(x for x in b.resolution if x["old"] == "K01")
    assert link["new"] == "K02" and link["path"] == "meko" and link["source"].startswith("Meko ")
    assert any(n.startswith("supersession K01 -> K02 read from Meko") for n in b.notes)
    assert b.as_dict()["resolution"] == b.resolution
    turn = p.meko.s["conversations"][b.conversation_id]["messages"][-1]
    assert json.loads(turn["metadata"])["supersession_paths"] == b.resolution
    assert "read from Meko" in turn["reasoning"]


def test_meko_is_the_source_even_when_the_index_column_is_empty():
    """The chain link comes from Meko: blank the index's superseded_by and it still resolves."""
    p = _p()
    _reverse(p)
    p.ledger.execute("UPDATE decisions SET superseded_by = NULL WHERE id = 'K01'")
    trace: list[dict] = []
    cur = p._resolve_hit("K01", None, None, trace)
    assert cur["id"] == "K02"
    assert trace == [{"old": "K01", "new": "K02", "path": "meko",
                      "source": "Meko knowledge-base lookup by record id"}]


def test_a_record_that_only_exists_as_a_memory_is_found_by_the_memory_lookup():
    p = _p()
    _reverse(p)
    p.meko.s["chunks"] = [c for c in p.meko.s["chunks"] if MARK not in c["chunk_text"]]
    trace: list[dict] = []
    assert p._resolve_hit("K01", None, None, trace)["id"] == "K02"
    assert trace[0]["path"] == "meko" and trace[0]["source"] == "Meko memory lookup by record id"


def test_resolution_falls_back_to_the_postgres_index_when_meko_has_no_record():
    p = _p()
    _reverse(p)
    _wipe_records(p)
    b = p.as_agent("opencode:x").brief(TASK)
    assert "K02" in b.decision_ids and "K01" not in b.decision_ids
    link = next(x for x in b.resolution if x["old"] == "K01")
    assert link["path"] == "postgres" and "Meko returned no supersession record" in link["source"]
    assert any("read from the Postgres index (fallback)" in n for n in b.notes)


def test_lookups_can_be_switched_off_and_then_the_index_answers(monkeypatch):
    p = _p()
    _reverse(p)
    monkeypatch.setenv("PRECEDENT_MEKO_LOOKUP", "0")
    calls = len(p.meko.s["calls"])
    trace: list[dict] = []
    assert p._resolve_hit("K01", None, {}, trace)["id"] == "K02"
    assert trace[0]["path"] == "postgres" and len(p.meko.s["calls"]) == calls


def test_a_record_naming_a_decision_the_index_does_not_hold_falls_back_and_says_so():
    p = _p()
    _reverse(p)
    _wipe_records(p)
    p.meko.call("memory_add", text="Supersession record: K01 -> K77. Decision K01 was superseded.")
    trace: list[dict] = []
    assert p._resolve_hit("K01", None, None, trace)["id"] == "K02"
    assert trace[0]["path"] == "postgres" and "K77" in trace[0]["source"]


def test_review_resolves_from_meko_names_the_path_and_cites_the_meko_record():
    p = _p()
    _reverse(p)
    old = {"ledgerline/keys.py": ""}
    new = {"ledgerline/keys.py": "import hashlib\n\n\ndef hash_api_key(key):\n"
                                 "    return hashlib.sha256(key.encode()).hexdigest()\n"}
    r = p.as_agent("reviewer").review(old, new, "pr-1", author_agent="opencode:x")
    assert r.verdict == "block" and r.findings[0]["decision_id"] == "K02"
    assert f"Meko record: memory {p.ledger.decision('K02')['memory_id']}" in r.report
    link = next(x for x in r.resolution if x["old"] == "K01")
    assert link["path"] == "meko"
    assert "## Superseded decisions met by this review" in r.report
    assert "K01 -> K02: read from the supersession record in Meko" in r.report
    assert r.as_dict()["resolution"] == r.resolution
    _wipe_records(p)
    r2 = p.as_agent("reviewer").review(old, new, "pr-2", author_agent="opencode:x")
    assert r2.verdict == "block"
    assert "K01 -> K02: read from the Postgres index (fallback)" in r2.report


def test_supersessions_lists_the_chain_as_read_from_meko():
    p = _p(promote=True)
    _reverse(p)
    rows = p.supersessions()
    assert [(r["old"], r["new"]) for r in rows] == [("K01", "K02")]
    assert "collective memory" in rows[0]["sources"] and "knowledge document" in rows[0]["sources"]
    assert rows[0]["agrees_with_index"] and RECORD_RX.match(rows[0]["statement"])
    # it is read from Meko, not from the ledger: without the records the list is empty
    _wipe_records(p)
    assert p.supersessions() == []
    assert p.ledger.decision("K01")["superseded_by"] == "K02"


def test_cli_supersessions(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert cli.main(["--offline", "learn", "--id", "K01", "--active", "--title",
                     "API keys are stored as SHA-256 hashes", "--rule", OLD_RULE]) == 0
    assert cli.main(["--offline", "supersessions"]) == 0
    assert "no supersession record" in capsys.readouterr().out
    assert cli.main(["--offline", "supersede", "K01", "--title", "API keys are stored with scrypt",
                     "--rule", NEW_RULE]) == 0
    capsys.readouterr()
    assert cli.main(["--offline", "supersessions"]) == 0
    out = capsys.readouterr().out
    assert "read from Meko" in out and "K01 -> " in out and "index agrees" in out
