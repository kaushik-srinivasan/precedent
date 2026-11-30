"""A recall finds the work already done under a decision that was later reversed."""
import pytest

from precedent import cli, mcp_server
from precedent.core import Precedent
from precedent.fake_meko import FakeMeko
from precedent.ledger import Ledger
from precedent.meko import MekoError

OLD_CODE = "import hashlib\n\ndef hash_key(key):\n    return hashlib.sha256(key).hexdigest()\n"
NEW_CODE = "import hashlib\n\ndef hash_key(key):\n    return hashlib.scrypt(key, salt=b's', n=2, r=8, p=1)\n"
TASK = "Add keys.py with hash_api_key so only a hashed copy of each merchant API key is kept"


def _p():
    p = Precedent(FakeMeko("maintainer"), Ledger(":memory:"))
    p.learn("API keys are stored as SHA-256 hashes", "Store only hashlib.sha256(key).hexdigest() of a key.",
            scope=["ledgerline/*.py"], decision_id="K01", status="active",
            when="code stores a merchant API key")
    return p


def _reverse(p):
    return p.supersede("K01", "API keys are stored with scrypt", "Hash merchant API keys with hashlib.scrypt.",
                       decision_id="K02", ban=[r"hashlib\.sha256"], when="code stores a merchant API key",
                       origin="SHA-256 is too fast to protect a leaked key table.")


def test_a_briefed_session_is_listed_and_told_in_its_next_brief_and_nobody_else_is():
    p = _p()
    alice, bob = p.as_agent("codex:alice"), p.as_agent("claude_code:bob")
    first = alice.brief(TASK)
    assert "K01" in first.decision_ids and "Recall notice" not in first.text
    new = _reverse(p)
    sessions = p.ledger.execute("SELECT * FROM recall_items WHERE kind = 'session'")
    assert [(s["agent"], s["ref"], s["state"]) for s in sessions] == [
        ("codex:alice", first.conversation_id, "notified")]
    assert new["recall"]["counts"]["session"] == 1

    again = alice.brief(TASK)
    assert again.text.startswith("## Recall notice")
    assert "K02" in again.decision_ids and "K01" not in again.decision_ids
    for words in ("Store only hashlib.sha256", "Hash merchant API keys with hashlib.scrypt",
                  "SHA-256 is too fast", "Reversed by maintainer on"):
        assert words in again.text
    assert "Recall notice" not in bob.brief(TASK).text
    assert bob.recall_notice("claude_code:bob") is None
    assert "K01" in p.recall_notice("someone-else", conversation_id=first.conversation_id)


def test_open_changes_and_shipped_lines_are_checked_against_the_new_decision():
    p = _p()
    p.review({}, {"ledgerline/old_ok.py": OLD_CODE}, "PR-1", author_agent="codex:alice")   # passes under K01
    _reverse(p)
    r = p.recall("K01",
                 tree={"ledgerline/keys.py": OLD_CODE, "ledgerline/safe.py": NEW_CODE,
                       "docs/notes.py": OLD_CODE},                       # outside the decision's scope
                 changes={"PR-7": {"ledgerline/tokens.py": OLD_CODE}, "PR-8": {"ledgerline/tokens.py": NEW_CODE}})
    assert (r["old"], r["new"]) == ("K01", "K02")
    assert r["counts"] == {"session": 0, "change": 2, "shipped": 1}
    by_ref = {i["ref"]: i for i in r["items"] if i["kind"] == "change"}
    assert set(by_ref) == {"PR-7", "PR-1"}                               # PR-8 follows the new rule
    assert (by_ref["PR-7"]["state"], by_ref["PR-7"]["file"], by_ref["PR-7"]["line"]) == (
        "blocked", "ledgerline/tokens.py", 4)
    assert (by_ref["PR-1"]["state"], by_ref["PR-1"]["agent"]) == ("open", "codex:alice")
    shipped = [i for i in r["items"] if i["kind"] == "shipped"]
    assert [(i["file"], i["line"], i["state"]) for i in shipped] == [("ledgerline/keys.py", 4, "open")]
    assert "hashlib.sha256" in shipped[0]["snippet"]

    # the same rows are in the ledger, and the receipt says it in plain words
    assert p.ledger.execute("SELECT COUNT(*) AS n FROM recall_items WHERE recall_id = ?",
                            (r["id"],))[0]["n"] == 3
    for words in ("What changed and why", "Who was told", "What was stopped", "PR-7",
                  "What already shipped and where", "ledgerline/keys.py:4", "SHA-256 is too fast"):
        assert words in r["receipt"]
    assert "datapack" not in r["receipt"].lower() and "ledger " not in r["receipt"].lower()


def test_a_recall_leaves_a_trace_a_notice_and_a_receipt_in_meko():
    p = _p()
    _reverse(p)
    r = p.recall("K01")
    s = p.meko.s
    msg = s["conversations"][r["conversation_id"]]["messages"][0]
    assert msg["reasoning"] and msg["plan"]
    assert s["artifacts"][r["artifact_hash"]]["content"].decode("utf-8") == r["receipt"]
    notices = [m["memory"] for m in s["memories"].values() if m["memory"].startswith("RECALL:")]
    assert notices and "K01" in notices[0] and "K02" in notices[0] and "Reason: SHA-256" in notices[0]
    assert p.ledger.execute("SELECT COUNT(*) AS n FROM events WHERE kind = 'recalled'")[0]["n"] == 2


def test_supersede_triggers_a_recall_and_still_returns_the_new_decision():
    p = _p()
    new = _reverse(p)
    assert (new["id"], new["status"], new["title"]) == ("K02", "active", "API keys are stored with scrypt")
    assert new["memory_id"] and new["conversation_id"]
    assert p.ledger.decision("K01")["superseded_by"] == "K02"
    rows = p.ledger.execute("SELECT * FROM recalls")
    assert [(r["id"], r["old_id"], r["new_id"], r["issued_by"]) for r in rows] == [
        (new["recall"]["id"], "K01", "K02", "maintainer")]


def test_a_failing_recall_or_a_failing_meko_does_not_lose_anything(monkeypatch):
    p = _p()
    monkeypatch.setattr(p.meko, "put_artifact", lambda *a, **k: (_ for _ in ()).throw(MekoError("down")))
    new = _reverse(p)                                   # Meko fails inside the recall
    assert new["id"] == "K02" and new["recall"]["artifact_hash"] is None
    assert p.ledger.execute("SELECT COUNT(*) AS n FROM recalls")[0]["n"] == 1
    monkeypatch.setattr(Precedent, "recall", lambda *a, **k: 1 / 0)
    newer = p.supersede("K02", "API keys are stored with argon2", "Hash merchant API keys with argon2.")
    assert newer["status"] == "active" and "error" in newer["recall"]
    assert p.ledger.decision("K02")["superseded_by"] == newer["id"]


def test_recall_needs_a_reversed_decision():
    with pytest.raises(MekoError):
        _p().recall("K01")


def test_mcp_tool_returns_the_notice_or_says_none_applies():
    p = _p()
    alice = p.as_agent("codex:alice")
    alice.brief(TASK)
    assert mcp_server.handle_tool(alice, "precedent_recall_notice", {}) == "no recall applies"
    _reverse(p)
    assert "K01" in mcp_server.handle_tool(p, "precedent_recall_notice", {"agent": "codex:alice"})
    assert "## Recall notice" in mcp_server.handle_tool(alice, "precedent_brief", {"task": TASK})


def test_cli_recall_prints_a_receipt_offline(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "main" / "ledgerline").mkdir(parents=True)
    (tmp_path / "main" / "ledgerline" / "keys.py").write_text(OLD_CODE, encoding="utf-8")
    (tmp_path / "pr7" / "ledgerline").mkdir(parents=True)
    (tmp_path / "pr7" / "ledgerline" / "tokens.py").write_text(OLD_CODE, encoding="utf-8")
    assert cli.main(["--offline", "learn", "--id", "K01", "--active", "--title", "API keys are stored as SHA-256 hashes",
                     "--rule", "Store only the SHA-256 hash of a key.", "--scope", "ledgerline/*.py"]) == 0
    assert cli.main(["--offline", "supersede", "K01", "--title", "API keys are stored with scrypt",
                     "--rule", "Hash merchant API keys with hashlib.scrypt.", "--ban", r"hashlib\.sha256"]) == 0
    capsys.readouterr()
    assert cli.main(["--offline", "recall", "K01", "--tree", "main", "--change", "PR-7=pr7"]) == 0
    out = capsys.readouterr().out
    assert "# Recall: K01 was reversed by" in out
    assert "PR-7" in out and "ledgerline/keys.py:4" in out and "artifact " in out
    assert cli.main(["--offline", "recall", "K01", "--change", "nonsense"]) == 1
