"""Precedent can be overturned: a decision that keeps being waived gets an amendment proposed."""
import json

import pytest

from precedent import cli, mcp_server
from precedent.core import Precedent
from precedent.fake_meko import FakeMeko
from precedent.ledger import Ledger
from precedent.meko import MekoError

RULE = "We will stop using default exports except when absolutely necessary."
BAN = [r"^\s*export\s+default\b"]


def _p():
    p = Precedent(FakeMeko("maintainer"), Ledger(":memory:"))
    p.learn("Avoid default exports", RULE, scope=["plugins/*"], ban=BAN, decision_id="A3",
            status="active")
    return p


def _events(p, kind):
    return p.ledger.execute("SELECT * FROM events WHERE kind = ? ORDER BY created_at", (kind,))


def test_an_agent_appeal_is_a_ledger_row_and_one_meko_turn_with_the_reason():
    p = _p()
    bob = p.as_agent("claude_code:bob")
    a = bob.appeal("A3", "Yarn plugins must default-export the plugin object.", change_ref="PR-7",
                   file="plugins/y/src/index.ts", line=38, snippet="export default plugin;")
    row = p.appeals("A3")[0]
    assert (row["agent"], row["source"], row["state"], row["change_ref"], row["line"]) == (
        "claude_code:bob", "agent", "open", "PR-7", 38)
    assert row["reason"] == "Yarn plugins must default-export the plugin object."
    turns = p.meko.s["conversations"][a["conversation_id"]]["messages"]
    assert len(turns) == 1 and "Yarn plugins" in turns[0]["reasoning"]
    assert a["open_appeals"] == 1 and a["amendment"] is None
    with pytest.raises(MekoError):
        bob.appeal("A3", "   ")                      # no written reason, no appeal
    with pytest.raises(MekoError):
        bob.appeal("NOPE", "anything")


def test_the_third_reasoned_appeal_proposes_one_amendment_and_no_later_one_does():
    p = _p()
    assert not p.appeal("A3", "Yarn plugins need a default export.")["amendment"]
    assert not p.appeal("A3", "yarn plugins need a default export")["amendment"]   # same reason
    third = p.appeal("A3", "React.lazy modules need a default export.")
    assert third["amendment_proposed_now"] and third["amendment"] == "D04"
    prop = p.ledger.decision("D04")
    assert prop["status"] == "proposed" and prop["title"] == "Amend A3: Avoid default exports"
    assert prop["rule"] == (RULE + " Proposed exception: (1) Yarn plugins need a default export. "
                                   "(2) React.lazy modules need a default export.")
    assert prop["origin"] == "Proposed after 3 appeals against A3."
    assert prop["ban"] == []                         # no pattern is invented for the proposal
    mem = p.meko.s["memories"][prop["memory_id"]]["memory"]
    assert mem.startswith("Decision D04 (proposed): Amend A3") and "Proposed exception:" in mem
    assert [(e["ref"], e["detail"]) for e in _events(p, "amendment_proposed")] == [("A3", "D04")]

    fourth = p.appeal("A3", "Storybook stories need a default export.")
    assert fourth["amendment"] == "D04" and not fourth["amendment_proposed_now"]
    assert len(_events(p, "amendment_proposed")) == 1
    x = p.explain("A3")
    assert (x["appeals"], x["open_appeals"], x["amendment"]) == (4, 4, "D04")
    assert "amendment D04 is proposed" in p.render_explain(x)


def test_at_most_five_distinct_reasons_and_the_threshold_comes_from_the_environment(monkeypatch):
    monkeypatch.setenv("PRECEDENT_APPEAL_THRESHOLD", "7")
    p = _p()
    for i in range(6):
        assert not p.appeal("A3", f"Reason number {i}.")["amendment"]
    assert p.appeal("A3", "Reason number 6.")["amendment_proposed_now"]
    rule = p.ledger.decision("D04")["rule"]
    assert "(5) Reason number 4." in rule and "(6)" not in rule and "number 5" not in rule
    monkeypatch.setenv("PRECEDENT_APPEAL_THRESHOLD", "0")       # 0 turns proposals off
    q = _p()
    for i in range(5):
        assert not q.appeal("A3", f"Reason {i}.")["amendment"]


def test_every_line_the_judge_waives_is_an_appeal_and_enough_of_them_propose_an_amendment():
    p = _p()
    code = {f"plugins/p{i}/src/alpha.ts": "export default createBackendPlugin({});\n"
            for i in range(3)}
    code["plugins/p0/src/util.ts"] = "export default function helper() {}\n"

    def model(prompt):
        items = [ln for ln in prompt.splitlines() if "| file " in ln]
        return json.dumps([{"n": n, "verdict": "break" if "util.ts" in ln else "exception",
                            "reason": "" if "util.ts" in ln else
                            "The backend system loads a plugin from its default export."}
                           for n, ln in enumerate(items, 1)])

    r = p.review({}, code, "PR-9", author_agent="codex:alice", judge=model)
    assert r.verdict == "block" and len(r.waived) == 3
    rows = p.appeals("A3")
    assert [(a["source"], a["agent"], a["change_ref"], a["state"]) for a in rows] == [
        ("judge", "codex:alice", "PR-9", "open")] * 3
    assert {a["file"] for a in rows} == {f"plugins/p{i}/src/alpha.ts" for i in range(3)}
    assert rows[0]["reason"] == "The backend system loads a plugin from its default export."
    assert r.amendments[0]["decision_id"] == "A3"
    prop = p.ledger.decision(r.amendments[0]["proposal_id"])
    assert prop["status"] == "proposed" and prop["rule"].endswith(
        "Proposed exception: (1) The backend system loads a plugin from its default export.")
    assert f"Amendment {prop['id']} to A3 was proposed" in r.report
    # the blocking finding tells the agent it can appeal
    assert 'precedent appeal A3 --reason "..."' in r.report and "precedent_appeal" in r.report


def test_a_waiver_without_a_reason_does_not_count_towards_the_threshold():
    p = _p()
    code = {f"plugins/p{i}/src/alpha.ts": "export default x;\n" for i in range(4)}
    silent = json.dumps([{"n": n, "verdict": "exception", "reason": ""} for n in range(1, 5)])
    r = p.review({}, code, "PR-1", judge=lambda _prompt: silent)
    assert len(p.appeals("A3")) == 4 and not r.amendments
    assert not _events(p, "amendment_proposed")


def test_accepting_supersedes_the_original_keeps_its_checks_and_closes_the_appeals():
    p = _p()
    for reason in ("Yarn plugins need it.", "React.lazy needs it.", "Storybook needs it."):
        p.appeal("A3", reason)
    out = p.resolve_amendment("D04", accept=True)
    old, new = p.ledger.decision("A3"), p.ledger.decision("D04")
    assert (old["status"], old["superseded_by"]) == ("superseded", "D04")
    assert new["status"] == "active" and new["title"] == "Avoid default exports"
    assert new["ban"] == BAN                         # the check is the original's, unchanged
    assert new["rule"] == (RULE + " Exceptions: (1) Yarn plugins need it. (2) React.lazy needs "
                                  "it. (3) Storybook needs it.")
    assert out["accepted"] and out["exceptions"].startswith("(1) Yarn plugins need it.")
    assert [a["state"] for a in p.appeals("A3", None)] == ["accepted"] * 3
    assert p.appeals("A3") == [] and p.explain("A3")["amendment"] is None
    assert [e["detail"] for e in _events(p, "amendment_accepted")] == ["D04"]
    assert p.ledger.resolve("A3")["id"] == "D04"
    texts = [m["memory"] for m in p.meko.s["memories"].values()]
    assert not any("(proposed)" in t for t in texts)             # the proposal memory is gone
    assert any(t.startswith("Decision D04 (active): Avoid default exports") for t in texts)
    with pytest.raises(MekoError):
        p.resolve_amendment("D04", accept=False)                 # already decided
    with pytest.raises(MekoError):
        p.appeal("A3", "too late")                               # A3 is no longer in force

    # the amended rule's own exceptions are not appealed again by the judge
    code = {f"plugins/p{i}/src/alpha.ts": "export default x;\n" for i in range(3)}
    waive = json.dumps([{"n": n, "verdict": "exception", "reason": "Yarn plugins need it."}
                        for n in range(1, 4)])
    r = p.review({}, code, "PR-2", judge=lambda _prompt: waive)
    assert r.verdict == "pass" and len(r.waived) == 3 and p.appeals("D04") == []


def test_rejecting_closes_the_proposal_and_the_original_stands():
    p = _p()
    for reason in ("a is needed.", "b is needed.", "c is needed."):
        p.appeal("A3", reason)
    out = p.resolve_amendment("D04", accept=False)
    assert out["accepted"] is False and out["status"] == "rejected"
    assert p.ledger.decision("A3")["status"] == "active"
    assert p.ledger.decision("D04")["status"] == "superseded"
    assert [a["state"] for a in p.appeals("A3", None)] == ["rejected"] * 3
    assert "REJECTED" in p.meko.s["memories"][p.ledger.decision("D04")["memory_id"]]["memory"]
    b = p.brief("add a default export to the yarn plugin entry point")
    assert "D04" not in b.decision_ids and "Proposed exception" not in b.text
    # exactly one proposal per decision, even after a rejection
    for reason in ("d is needed.", "e is needed.", "f is needed."):
        assert p.appeal("A3", reason)["amendment"] is None
    assert len(_events(p, "amendment_proposed")) == 1
    with pytest.raises(MekoError):
        p.resolve_amendment("A3", accept=True)                   # not an amendment


def test_mcp_tool_lets_a_blocked_agent_appeal():
    p = _p()
    text = mcp_server.handle_tool(p, "precedent_appeal", {
        "decision": "A3", "reason": "Yarn plugins need it.", "ref": "PR-7",
        "file": "plugins/y/index.ts", "line": 3, "snippet": "export default plugin;"})
    assert "filed against A3 (1 open)" in text and "stays blocked" in text
    assert p.appeals("A3")[0]["snippet"] == "export default plugin;"
    assert "precedent_appeal" in [t["name"] for t in mcp_server.TOOLS]


def test_cli_appeal_appeals_and_amend_offline(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("PRECEDENT_APPEAL_THRESHOLD", raising=False)
    assert cli.main(["--offline", "learn", "--title", "Avoid default exports", "--rule", RULE,
                     "--id", "A3", "--active", "--ban", BAN[0]]) == 0
    for i, reason in enumerate(("Yarn plugins need it.", "React.lazy needs it.",
                                "Storybook needs it.")):
        assert cli.main(["--offline", "--agent", "codex:alice", "appeal", "A3", "--reason",
                         reason, "--ref", f"PR-{i}", "--file", "plugins/a.ts", "--line", "4"]) == 0
    out = capsys.readouterr().out
    assert "amendment D04 is now proposed" in out
    assert cli.main(["--offline", "appeals", "A3"]) == 0
    out = capsys.readouterr().out
    assert "3 appeal(s) against A3" in out and "plugins/a.ts:4" in out and "codex:alice" in out
    assert cli.main(["--offline", "explain", "A3"]) == 0
    assert "Appeals      3 filed, 3 open; amendment D04" in capsys.readouterr().out
    assert cli.main(["--offline", "amend", "D04", "--accept"]) == 0
    assert "A3 is superseded by D04; 3 appeal(s) accepted" in capsys.readouterr().out
    assert cli.main(["--offline", "appeals", "A3", "--state", "accepted"]) == 0
    assert "3 appeal(s)" in capsys.readouterr().out
    assert cli.main(["--offline", "amend", "D04", "--reject"]) == 1      # already decided
