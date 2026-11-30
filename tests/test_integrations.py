"""The MCP server, the prompt hook, the agent adapters and the CLI."""
import io
import json

import pytest

from bench.run import STANDARDS, TEMPLATE
from precedent import cli, hook, mcp_server
from precedent.agents import AgentResult, parse_opencode_events
from precedent.core import Precedent
from precedent.fake_meko import FakeMeko
from precedent.ledger import Ledger


@pytest.fixture()
def p():
    prec = Precedent(FakeMeko("seed"), Ledger(":memory:"))
    prec.seed(STANDARDS, log=lambda _m: None)
    return prec


def _rpc(p, *requests):
    stdin = io.StringIO("".join(json.dumps(r) + "\n" for r in requests))
    stdout = io.StringIO()
    mcp_server.serve(p, stdin, stdout)
    return [json.loads(line) for line in stdout.getvalue().splitlines()]


def test_mcp_handshake_and_tool_list(p):
    out = _rpc(p, {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                   "params": {"protocolVersion": "2025-03-26"}},
               {"jsonrpc": "2.0", "method": "notifications/initialized"},
               {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert out[0]["result"]["serverInfo"]["name"] == "precedent"
    assert [t["name"] for t in out[1]["result"]["tools"]] == [
        "precedent_brief", "precedent_review", "precedent_appeal", "precedent_learn",
        "precedent_explain",
        "precedent_recall_notice", "precedent_recall_ack", "precedent_stats"]


def test_mcp_brief_learn_review_roundtrip(p, tmp_path):
    head = tmp_path / "head"
    import shutil
    shutil.copytree(TEMPLATE, head)
    (head / "ledgerline" / "x.py").write_text("import os\nKEY = os.getenv('K')\n")
    out = _rpc(
        p,
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {
            "name": "precedent_learn", "arguments": {
                "title": "Retries use jitter", "rule": "Add jitter to every retry backoff."}}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
            "name": "precedent_brief", "arguments": {"task": "add jitter to the retry backoff"}}},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {
            "name": "precedent_review", "arguments": {"base": str(TEMPLATE), "head": str(head)}}},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {
            "name": "nope", "arguments": {}}},
        {"jsonrpc": "2.0", "id": 5, "method": "bogus"})
    assert "Recorded D15" in out[0]["result"]["content"][0]["text"]
    assert "D15" in out[1]["result"]["content"][0]["text"]
    assert "D14" in out[2]["result"]["content"][0]["text"]
    assert out[3]["result"]["isError"] is True
    assert out[4]["error"]["code"] == -32601


def test_hook_briefs_coding_prompts_only(p):
    assert hook.run({"prompt": "thanks!"}, p) == ""
    assert hook.run({"prompt": "/help"}, p) == ""
    text = hook.run({"prompt": "Implement a job that reads settings from the environment"}, p)
    assert "D14" in text and "Precedent brief" in text


def test_opencode_event_stream_is_summed_over_steps():
    stream = "\n".join(json.dumps(e) for e in [
        {"type": "step_start", "part": {}},
        {"type": "tool_use", "part": {"tool": "read"}},
        {"type": "step_finish", "part": {"tokens": {"input": 100, "output": 5, "reasoning": 2,
                                                    "cache": {"read": 900, "write": 10}}, "cost": 0}},
        {"type": "text", "part": {"text": "done"}},
        {"type": "step_finish", "part": {"tokens": {"input": 50, "output": 20,
                                                    "cache": {"read": 1000, "write": 0}}}},
    ]) + "\nnot json\n"
    r = parse_opencode_events(stream, AgentResult("opencode", "m"))
    assert (r.steps, r.input_tokens, r.cache_read_tokens, r.output_tokens) == (2, 150, 1900, 27)
    assert r.prompt_tokens == 2060 and r.text == "done" and r.tool_calls == ["read"]


def test_cli_offline_end_to_end(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert cli.main(["--offline", "seed", str(STANDARDS)]) == 0
    assert cli.main(["--offline", "--agent", "codex:demo", "learn", "--title", "Jitter",
                     "--rule", "Add jitter to retry backoff.", "--origin", "PR 9"]) == 0
    assert cli.main(["--offline", "--json", "brief", "add", "jitter", "to", "retry", "backoff"]) == 0
    out = capsys.readouterr().out
    assert '"decision_ids"' in out and "D15" in out
    assert cli.main(["--offline", "promote", "D15"]) == 0
    assert cli.main(["--offline", "stats"]) == 0
    assert cli.main(["--offline", "doctor"]) == 0
    assert "sqlite" in capsys.readouterr().out


def test_ledger_snapshot_roundtrip(p, tmp_path):
    rows = p.ledger.export_decisions()
    other = Ledger(":memory:")
    assert other.import_decisions(json.loads(json.dumps(rows, default=str))) == len(rows) == 11
    d = other.decision("D05")
    assert d["ban"] and d["scope"] == ["ledgerline/**/*.py"] and d["status"] == "active"
