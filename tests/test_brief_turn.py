"""PRECEDENT_BRIEF_TURN=0: a brief saves no Meko conversation turn and is otherwise the same.

Runs on the in-process stand-in for Meko and an in-memory ledger; no network.
"""
import collections
import re

import pytest

from bench.run import STANDARDS
from precedent.core import Precedent
from precedent.fake_meko import FakeMeko
from precedent.ledger import Ledger

TASK = "Add ledgerline/keys.py that stores a merchant API key hash"


def _store() -> Precedent:
    p = Precedent(FakeMeko("seed"), Ledger(":memory:"))
    p.seed(STANDARDS, log=lambda _m: None)
    p.auto_tidy = False
    return p


def _brief(monkeypatch, value):
    if value is None:
        monkeypatch.delenv("PRECEDENT_BRIEF_TURN", raising=False)
    else:
        monkeypatch.setenv("PRECEDENT_BRIEF_TURN", value)
    p = _store()
    calls = len(p.meko.s["calls"])
    briefs = len(p.ledger.execute("SELECT id FROM briefs"))
    b = p.as_agent("aider:x").brief(TASK)
    made = collections.Counter(p.meko.s["calls"][calls:])
    return b, made, len(p.ledger.execute("SELECT id FROM briefs")) - briefs


@pytest.mark.parametrize("value", [None, "1"])
def test_by_default_a_brief_saves_one_turn(monkeypatch, value):
    _b, made, rows = _brief(monkeypatch, value)
    assert made["conversation_add_message"] == 1 and rows == 1


def test_the_flag_skips_exactly_the_turn_and_nothing_else(monkeypatch):
    on, made_on, rows_on = _brief(monkeypatch, None)
    off, made_off, rows_off = _brief(monkeypatch, "0")
    assert made_off["conversation_add_message"] == 0
    # every other Meko call is made as before, and the ledger still records the brief
    assert made_on - collections.Counter({"conversation_add_message": 1}) == made_off
    assert rows_off == rows_on == 1
    assert off.decision_ids == on.decision_ids and off.text == on.text
    assert off.conversation_id


# ------------------------------------------- PRECEDENT_RECORD_TURN=0 (learn, supersede, recall)
def _reverse(monkeypatch, value):
    """A decision recorded, a session briefed with it, the decision reversed: the calls made
    and what the recall delivers to that session afterwards."""
    if value is None:
        monkeypatch.delenv("PRECEDENT_RECORD_TURN", raising=False)
    else:
        monkeypatch.setenv("PRECEDENT_RECORD_TURN", value)
    monkeypatch.setenv("PRECEDENT_BRIEF_TURN", "0")
    monkeypatch.setenv("PRECEDENT_WRITE_BACK", "0")
    p = Precedent(FakeMeko("seed"), Ledger(":memory:"))
    p.auto_tidy = False
    calls = len(p.meko.s["calls"])
    old = p.as_agent("lead").learn("Keys are hashed with sha256", "Hash API keys with sha256.",
                                   scope=["ledgerline/**/*.py"], decision_id="R01",
                                   status="active")
    b = p.as_agent("aider:D21").brief("Add ledgerline/keys.py that hashes a merchant API key")
    new = p.as_agent("lead").supersede(old["id"], "Keys are hashed with scrypt",
                                       "Hash API keys with scrypt.", decision_id="R51")
    notice = re.sub(r"\d{4}-\d\d-\d\d \d\d:\d\d", "<time>", p.recall_notice("aider:D21") or "")
    items = p.ledger.execute("SELECT kind, agent, state FROM recall_items")
    return (collections.Counter(p.meko.s["calls"][calls:]), b.decision_ids, notice,
            new["recall"]["counts"], items)


def test_the_record_flag_skips_only_the_turns_and_the_recall_delivers_the_same(monkeypatch):
    made_on, ids_on, notice_on, counts_on, items_on = _reverse(monkeypatch, None)
    made_off, ids_off, notice_off, counts_off, items_off = _reverse(monkeypatch, "0")
    # by default: one turn per recorded decision (two: the original and its successor) and
    # one for the recall's receipt
    assert made_on["conversation_add_message"] == 3
    assert made_off["conversation_add_message"] == 0
    assert made_on - collections.Counter({"conversation_add_message": 3}) == made_off
    # the session is listed and handed the same notice either way
    assert ids_on == ids_off == ["R01"]
    assert notice_on and notice_off == notice_on and "R51" in notice_off
    assert counts_on == counts_off and counts_off["session"] == 1
    assert items_on == items_off
