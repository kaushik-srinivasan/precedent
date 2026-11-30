"""A reversal is written back into Meko, so Meko's own search says the rule was replaced."""
import pytest

from precedent import cli
from precedent.core import Precedent
from precedent.fake_meko import FakeMeko
from precedent.ledger import Ledger
from precedent.meko import MekoError

OLD_RULE = "Store only hashlib.sha256(key).hexdigest() of a key."
NEW_RULE = "Hash merchant API keys with hashlib.scrypt."
HEAD = "SUPERSEDED by K02: API keys are stored with scrypt. " + NEW_RULE


def _p(promote=False):
    p = Precedent(FakeMeko("maintainer"), Ledger(":memory:"))
    p.learn("API keys are stored as SHA-256 hashes", OLD_RULE, scope=["ledgerline/*.py"],
            decision_id="K01", status="active", when="code stores a merchant API key")
    if promote:
        p.promote("K01")       # one-way: the memory becomes collective and a record is published
    return p


def _reverse(p):
    return p.supersede("K01", "API keys are stored with scrypt", NEW_RULE, decision_id="K02",
                       when="code stores a merchant API key")


def _written_back(p):
    return p.ledger.execute("SELECT * FROM events WHERE kind = 'written_back' ORDER BY created_at")


def test_supersede_rewrites_the_old_memory_and_uploads_a_superseding_document():
    p = _p()
    old_mem = p.ledger.decision("K01")["memory_id"]
    steps = _reverse(p)["write_back"]["steps"]
    assert steps["memory_update"]["ok"] and steps["document"]["ok"]
    text = p.meko.s["memories"][old_mem]["memory"]
    assert text.startswith("Decision K01 (SUPERSEDED by K02)") and NEW_RULE in text
    assert OLD_RULE not in text
    assert "skipped" in steps["memory_add"]          # the old memory itself now says it
    assert "skipped" in steps["retire"] and "skipped" in steps["verify"]
    assert steps["document"]["file"] == "superseded-k01-by-k02.md"
    chunks = [c["chunk_text"] for c in p.meko.s["chunks"] if "superseded-k01" in c["key"]]
    assert chunks and all(c.startswith("Section: " + HEAD) for c in chunks)
    history = next(c for c in chunks if "History" in c.splitlines()[0])
    assert OLD_RULE in history and "do not follow" in history
    ev = _written_back(p)
    assert len(ev) == 1 and ev[0]["ref"] == "K01"
    assert '"memory_update": true' in ev[0]["detail"] and '"new": "K02"' in ev[0]["detail"]


def test_the_document_starts_with_the_new_rule_and_marks_the_old_text_as_history():
    p = _p()
    _reverse(p)
    doc = p._superseded_record(p.ledger.decision("K01"), p.ledger.decision("K02"))
    assert doc.splitlines()[0] == "# " + HEAD
    assert doc.index("## History (superseded, do not follow)") < doc.index(OLD_RULE)
    assert "- Decision ID: K02" in doc


def test_a_promoted_memory_cannot_be_rewritten_so_a_short_memory_states_the_reversal():
    p = _p(promote=True)
    steps = _reverse(p)["write_back"]["steps"]
    assert steps["memory_update"]["ok"] is False and steps["memory_update"]["error"]
    assert steps["memory_add"]["ok"]
    text = p.meko.s["memories"][steps["memory_add"]["memory_id"]]["memory"]
    assert text == ("Decision K01 (API keys are stored as SHA-256 hashes) is superseded by "
                    "Decision K02 (API keys are stored with scrypt): " + NEW_RULE)
    detail = _written_back(p)[0]["detail"]
    assert '"memory_update": false' in detail and '"memory_add": true' in detail
    # running it again uploads nothing new and does not add the memory twice
    again = p.write_back("K01")["steps"]
    assert again["document"]["already_uploaded"] and "skipped" in again["memory_add"]
    assert sum("is superseded by Decision K02" in m["memory"]
               for m in p.meko.s["memories"].values()) == 1


def test_the_switch_leaves_meko_untouched_and_write_back_can_run_later(monkeypatch):
    monkeypatch.setenv("PRECEDENT_WRITE_BACK", "0")
    p = _p()
    old_mem = p.ledger.decision("K01")["memory_id"]
    new = _reverse(p)
    assert "write_back" not in new and not _written_back(p)
    assert OLD_RULE in p.meko.s["memories"][old_mem]["memory"]       # still reads as law
    assert not any("superseded-k01" in c["key"] for c in p.meko.s["chunks"])
    assert p.ledger.decision("K01")["superseded_by"] == "K02"        # the ledger knows anyway
    out = p.write_back("K01")
    assert out["new"] == "K02" and out["steps"]["memory_update"]["ok"]
    assert OLD_RULE not in p.meko.s["memories"][old_mem]["memory"]
    assert len(_written_back(p)) == 1


def test_retire_deletes_the_old_decisions_own_records_and_nothing_else(tmp_path):
    p = _p(promote=True)                             # promote publishes K01's one-page record
    other = tmp_path / "hashing-guide.md"
    other.write_text("# Hashing guide\n\n## Keys\n\nStore only hashlib.sha256(key).hexdigest() "
                     "of a key, as the API keys record says.\n", encoding="utf-8")
    p.meko.upload_knowledge(other, p.meko.new_conversation("guide"))
    _reverse(p)                                      # default: nothing is deleted

    def keys():
        return {c["key"].split("/")[-1] for c in p.meko.s["chunks"] if not c.get("promoted")}

    assert any(k.startswith("decision-k01-") for k in keys())
    out = p.write_back("K01", retire=True)["steps"]["retire"]
    assert out["ok"] and out["found"] == 1 and len(out["deleted"]) == 1
    left = keys()
    assert not any(k.startswith("decision-k01-") for k in left)
    assert "hashing-guide.md" in left and "superseded-k01-by-k02.md" in left
    assert any(c.get("promoted") for c in p.meko.s["chunks"])        # collective memory stays


def test_a_meko_failure_in_any_step_never_breaks_the_supersession(monkeypatch):
    p = _p()
    real = p.meko.call

    def flaky(tool, **a):
        if tool in ("memory_update", "knowledgebase_search", "selflearning_query_log"):
            raise MekoError(f"{tool} is down")
        if tool == "memory_add" and "is superseded by" in a.get("text", ""):
            raise MekoError("memory_add is down")
        return real(tool, **a)

    def no_upload(path, cid):
        raise MekoError("storage rejected the upload")

    monkeypatch.setattr(FakeMeko, "call", lambda self, tool, **a: flaky(tool, **a))
    monkeypatch.setattr(FakeMeko, "upload_knowledge", lambda self, path, cid: no_upload(path, cid))
    new = _reverse(p)
    assert p.ledger.decision("K01")["superseded_by"] == "K02" and new["id"] == "K02"
    steps = new["write_back"]["steps"]
    assert [steps[k]["ok"] for k in ("memory_update", "document", "memory_add")] == [False] * 3
    assert "storage rejected" in steps["document"]["error"]
    assert "recall" in new and len(_written_back(p)) == 1
    out = p.write_back("K01", retire=True, verify=2)["steps"]
    assert out["retire"]["ok"] is False and out["verify"]["ok"] is False


def test_verify_replays_weak_searches_about_the_reversed_decision():
    p = _p()
    p.brief("Our service must keep merchant keys safe at rest once stored, which hashing approach")
    p.brief("Change the colour of the invoice PDF header")           # another topic
    _reverse(p)
    out = p.write_back("K01", verify=5)["steps"]["verify"]
    assert out["ok"] and out["replayed"] == 1
    assert out["results"][0]["outcome"] in ("improved", "no_change")


def test_write_back_needs_a_superseded_decision_and_follows_the_chain():
    p = _p()
    with pytest.raises(MekoError):
        p.write_back("K01")                          # not reversed yet
    with pytest.raises(MekoError):
        p.write_back("NOPE")
    _reverse(p)
    p.supersede("K02", "API keys are stored with argon2", "Hash merchant API keys with argon2id.",
                decision_id="K03")
    out = p.write_back("K01")                        # K01 -> K02 -> K03: name the law today
    assert out["new"] == "K03"
    assert any("SUPERSEDED by K03" in c["chunk_text"] for c in p.meko.s["chunks"])


def test_cli_write_back_offline(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PRECEDENT_WRITE_BACK", "0")
    assert cli.main(["--offline", "learn", "--title", "Keys are SHA-256", "--rule", OLD_RULE,
                     "--id", "K01", "--active"]) == 0
    assert cli.main(["--offline", "supersede", "K01", "--title", "Keys use scrypt", "--rule",
                     NEW_RULE, "--id", "K02"]) == 0
    capsys.readouterr()
    assert cli.main(["--offline", "write-back", "K01"]) == 0
    out = capsys.readouterr().out
    assert "K01 is superseded by D02" in out and "memory_update" in out and "ok" in out
    assert cli.main(["--offline", "write-back", "D02"]) == 1         # D02 is law, not reversed
