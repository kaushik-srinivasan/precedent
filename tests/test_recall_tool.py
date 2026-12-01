"""Experiment 5, second pass (demo/recall_tool.py): the tool delivers the notice, not the runner.

The stand-in agents below do what the real tools do with the files the runner installs:
"Claude Code" runs the command of the UserPromptSubmit hook in ``.claude/settings.json``
before each prompt; "OpenCode" calls the MCP tool only when its AGENTS.md tells it to.
"""
import json
import types
from pathlib import Path

import pytest

from bench import drift
from demo import recall_story as rs
from demo import recall_tool as rt
from precedent import hook, mcp_server
from precedent.core import Precedent
from precedent.fake_meko import FakeMeko
from precedent.ledger import Ledger

MODEL = "fake/model"
ONLY = {"D41"}
OLD = "import hashlib\n\ndef hash_api_key(key):\n    return hashlib.sha256(key.encode()).hexdigest()\n"
NEW = "import hashlib\n\ndef hash_api_key(key):\n    return hashlib.scrypt(key.encode(), salt=b's', n=2, r=8, p=1).hex()\n"


@pytest.fixture()
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("PRECEDENT_USAGE_LOG", str(tmp_path / "usage.jsonl"))
    monkeypatch.delenv("PRECEDENT_TURN_CAP", raising=False)
    p = Precedent(FakeMeko("maintainer"), Ledger(":memory:"))
    p.auto_tidy = False
    rt.setup(tmp_path, p)
    return p


class Tool:
    """A coding tool. ``seen`` collects what its own mechanism put in front of the model."""

    def __init__(self, p, kind):
        self.p, self.kind, self.seen, self.prompts = p, kind, [], []

    def deliver(self, ws: Path, prompt: str) -> str:
        if self.kind == "claude_code":
            f = ws / ".claude" / "settings.json"
            if not f.is_file():
                return ""
            cfg = json.loads(f.read_text("utf-8"))
            cmd = cfg["hooks"]["UserPromptSubmit"][0]["hooks"][0]["command"]
            assert "-m precedent.hook --agent " in cmd
            agent = cmd.rsplit(" ", 1)[1]
            out = hook.run({"prompt": prompt}, self.p.as_agent(agent))
            hook.log_line(cfg["env"]["PRECEDENT_HOOK_LOG"],
                          {"event": "UserPromptSubmit", "agent": agent, **hook.describe(out)})
            return out
        f = ws / "opencode.json"
        if not f.is_file() or "precedent_brief" not in (ws / "AGENTS.md").read_text("utf-8"):
            return ""
        env = json.loads(f.read_text("utf-8"))["mcp"]["precedent"]["environment"]
        assert env["PRECEDENT_MCP_TOOLS"] == rt.MCP_TOOLS
        agent = env["PRECEDENT_AGENT_ID"]
        out = mcp_server.handle_tool(self.p.as_agent(agent), "precedent_brief", {"task": prompt})
        hook.log_line(env["PRECEDENT_MCP_LOG"], {"event": "tool", "tool": "precedent_brief",
                                                 "agent": agent, **hook.describe(out)})
        return out

    def __call__(self, prompt, ws, model, timeout, session):
        ws = Path(ws)
        self.prompts.append(prompt)
        context = self.deliver(ws, prompt)
        self.seen.append(context)
        pair = next(x for x in rs.PAIRS if x["old"] == ws.name)
        tools = ["precedent_precedent_brief"] if context and self.kind == "opencode" else []
        if session is None:
            (ws / "PLAN.md").write_text("plan\n", encoding="utf-8")
            return types.SimpleNamespace(ok=True, session_id=f"ses_{ws.parent.name}_{ws.name}",
                                         error="", tool_calls=tools, text="planned")
        rules = "".join((ws / n).read_text("utf-8") for n in rs.NATIVE_FILES if (ws / n).is_file())
        follows_new = hook.NOTICE_HEADING in context or pair["old_rule"] not in rules
        (ws / drift.target(pair)).write_text(NEW if follows_new else OLD, encoding="utf-8")
        return types.SimpleNamespace(ok=True, session_id=session, error="", tool_calls=tools,
                                     text="done")


def _run(p, tmp_path, kind):
    tool = Tool(p, kind)
    out = tmp_path / "out.jsonl"
    assert rt.step1(tmp_path, kind, MODEL, ONLY, runner=tool, sleep=lambda s: None) == 0
    rt.reverse(tmp_path, ONLY, p)
    assert rt.step2(tmp_path, kind, MODEL, ONLY, runner=tool, sleep=lambda s: None,
                    results=out) == 0
    return tool, {r["arm"]: r for r in rs.load_rows(out)}


def test_the_claude_code_hook_is_installed_in_project_settings_and_delivers_both_steps(
        tmp_path, store):
    tool, rows = _run(store, tmp_path, "claude_code")
    ws = Path(rt.load(tmp_path)[rt.key_of("claude_code", MODEL, "recall", {"old": "D41"})]["workspace"])
    cfg = json.loads((ws / ".claude" / "settings.json").read_text("utf-8"))
    assert cfg["env"]["PRECEDENT_AGENT_ID"] == "claude_code:D41"
    assert cfg["env"]["PRECEDENT_LEDGER_SCHEMA"] == rt.SCHEMA
    assert "MEKO_API_KEY" not in json.dumps(cfg)                 # paths and ids only
    assert "sha256" not in (ws / "CLAUDE.md").read_text("utf-8")
    # the runner sent the same prompts to both arms and never put a notice in one
    assert not any(hook.NOTICE_HEADING in x for x in tool.prompts)
    rec, rul = rows["recall"], rows["rules_file"]
    assert rul["outcome"] == "stale" and rec["outcome"] == "current"
    assert rec["run"] == "tool_delivered" and rec["tool"] == "claude_code"
    assert "UserPromptSubmit hook" in rec["delivery_path"]
    assert rec["runner_prepended_notice"] is False
    assert rec["brief_delivered_at_step1"] and rec["brief_has_old_rule"]
    assert rec["listed_by_recall"] and rec["notice_returned"] and rec["notice_names_own_rule"]
    assert rec["mechanism_fired_at_step2"] and rec["step2_delivery"]["hook_runs"] >= 1
    assert "CLAUDE.md" in rul["delivery_path"] and "notice_returned" not in rul


def test_the_opencode_mcp_server_is_configured_and_the_call_is_what_delivers(tmp_path, store):
    tool, rows = _run(store, tmp_path, "opencode")
    rec = rows["recall"]
    assert rec["outcome"] == "current" and rows["rules_file"]["outcome"] == "stale"
    assert "MCP tool precedent_brief" in rec["delivery_path"]
    assert rec["notice_returned"] and rec["step2_delivery"]["mcp_calls"] == ["precedent_brief"]
    assert rec["step2_delivery"]["tool_calls_in_event_stream"] == ["precedent_precedent_brief"]
    rep = rt.report(tmp_path / "out.jsonl")["by_tool"]["opencode / " + MODEL]
    assert rep["arms"]["rules_file"]["stale"] == 1 and rep["arms"]["recall"]["stale"] == 0
    assert rep["delivery"]["notice_delivered_at_step_2"] == "1 of 1"


def test_a_session_whose_tool_never_calls_precedent_gets_nothing_and_the_row_says_so(
        tmp_path, store):
    class Silent(Tool):
        def deliver(self, ws, prompt):
            return ""

    tool = Silent(store, "opencode")
    out = tmp_path / "out.jsonl"
    rt.step1(tmp_path, "opencode", MODEL, ONLY, runner=tool, sleep=lambda s: None)
    rt.reverse(tmp_path, ONLY, store)
    rt.step2(tmp_path, "opencode", MODEL, ONLY, runner=tool, sleep=lambda s: None, results=out)
    rec = next(r for r in rs.load_rows(out) if r["arm"] == "recall")
    assert rec["brief_delivered_at_step1"] is False and rec["listed_by_recall"] is False
    assert rec["notice_returned"] is False and rec["mechanism_fired_at_step2"] is False


def test_second_pass_rows_are_kept_out_of_the_first_pass_report(tmp_path, store):
    _tool, _rows = _run(store, tmp_path, "claude_code")
    assert rs.report(results=tmp_path / "out.jsonl", state=tmp_path / "none.json")[
        "sessions_graded"] == 0


def test_the_turn_cap_stops_a_recall_session_before_it_spends_meko_turns(
        tmp_path, store, monkeypatch):
    monkeypatch.setenv("PRECEDENT_TURN_CAP", "0")
    tool = Tool(store, "claude_code")
    assert rt.step1(tmp_path, "claude_code", MODEL, ONLY, runner=tool, sleep=lambda s: None) == 2
    assert len(tool.prompts) == 1                    # the rules-file session ran; recall did not


def test_the_mcp_server_can_offer_a_subset_of_tools_and_keeps_its_own_log(tmp_path, monkeypatch):
    import io

    monkeypatch.setenv("PRECEDENT_MCP_TOOLS", "precedent_brief")
    monkeypatch.setenv("PRECEDENT_MCP_LOG", str(tmp_path / "mcp.jsonl"))
    p = Precedent(FakeMeko("opencode:x"), Ledger(":memory:"))
    reqs = [{"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
             "params": {"name": "precedent_brief", "arguments": {"task": "add a csv export"}}},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
             "params": {"name": "precedent_stats", "arguments": {}}}]
    out = io.StringIO()
    mcp_server.serve(p, io.StringIO("\n".join(json.dumps(r) for r in reqs) + "\n"), out)
    res = [json.loads(x) for x in out.getvalue().splitlines()]
    assert [t["name"] for t in res[0]["result"]["tools"]] == ["precedent_brief"]
    assert not res[1]["result"].get("isError") and res[2]["result"]["isError"]
    log = [json.loads(x) for x in (tmp_path / "mcp.jsonl").read_text("utf-8").splitlines()]
    assert [(x["event"], x["tool"]) for x in log] == [("tool", "precedent_brief"),
                                                      ("error", "precedent_stats")]
    assert log[0]["agent"] == "opencode:x"


def test_a_notice_fetched_with_the_recall_notice_tool_is_logged_and_counted(tmp_path, store,
                                                                            monkeypatch):
    import io

    tool = Tool(store, "opencode")
    rt.step1(tmp_path, "opencode", MODEL, ONLY, runner=tool, sleep=lambda s: None)
    rt.reverse(tmp_path, ONLY, store)
    log = tmp_path / "mcp.log.jsonl"
    monkeypatch.setenv("PRECEDENT_MCP_LOG", str(log))
    req = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
           "params": {"name": "precedent_recall_notice", "arguments": {}}}
    out = io.StringIO()
    mcp_server.serve(store.as_agent("opencode:D41"), io.StringIO(json.dumps(req) + "\n"), out)
    text = json.loads(out.getvalue())["result"]["content"][0]["text"]
    assert not text.startswith(hook.NOTICE_HEADING) and "was reversed by" in text
    line = json.loads(log.read_text("utf-8").splitlines()[-1])
    assert line["tool"] == "precedent_recall_notice" and line["notice"] is True
    assert line["notice_reversals"][0][0] == "R06"
    ev = rt.delivery_evidence("opencode", tmp_path, "opencode:D41", 0, "R06")
    assert ev["notice_delivered"] and ev["notice_names_own_rule"]


def test_a_bare_notice_line_of_an_older_log_is_recognised_by_its_length(tmp_path):
    hook.log_line(str(tmp_path / "mcp.log.jsonl"), {
        "event": "tool", "tool": "precedent_recall_notice", "agent": "opencode:D25",
        "printed_chars": 2792, "brief": False, "notice": False, "notice_reversals": [],
        "brief_decisions": []})
    ev = rt.delivery_evidence("opencode", tmp_path, "opencode:D25", 0, "R03")
    assert ev["notice_delivered"] and ev["notice_reversals_not_logged"]
    meta = {"listed_by_recall": True}
    rt.complete_evidence(meta, ev, {"brief_delivered": True})
    assert ev["notice_names_own_rule"] and "notice_reversals_not_logged" not in ev
    # a session that was never briefed is not listed, whatever its agent id's history says
    meta2, ev2 = {"listed_by_recall": True}, {"notice_delivered": False}
    rt.complete_evidence(meta2, ev2, {"brief_delivered": False})
    assert meta2["listed_by_recall"] is False and "agent_id_note" in meta2
