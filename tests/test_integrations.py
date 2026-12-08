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
        "precedent_supersede", "precedent_explain",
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



def _call(i, name, **arguments):
    return {"jsonrpc": "2.0", "id": i, "method": "tools/call",
            "params": {"name": name, "arguments": arguments}}


def test_mcp_supersede_replaces_a_decision_and_the_review_checks_the_new_rule(p, tmp_path):
    p.learn("Scratch files go in /tmp", "Write scratch files under /tmp/ledgerline.",
            scope=["ledgerline/**/*.py"], decision_id="S01", status="active")
    saved = []
    stdin = io.StringIO(json.dumps(_call(1, "precedent_supersede", decision="S01",
                                         title="No scratch files in /tmp",
                                         rule="Never write to /tmp/ledgerline; use the app data dir.",
                                         ban=["/tmp/ledgerline"], origin="security review")) + "\n")
    stdout = io.StringIO()
    mcp_server.serve(p, stdin, stdout, after_call=saved.append)
    out = json.loads(stdout.getvalue())
    text = out["result"]["content"][0]["text"]
    assert "isError" not in out["result"] and text.startswith("S01 superseded by S02")
    assert "/tmp/ledgerline" in text and saved == [p]
    old, new = p.ledger.decision("S01"), p.ledger.decision("S02")
    assert old["status"] == "superseded" and old["superseded_by"] == "S02"
    assert new["status"] == "active" and new["ban"] == ["/tmp/ledgerline"]
    assert new["scope"] == ["ledgerline/**/*.py"]        # inherited from S01
    head = tmp_path / "head"
    import shutil
    shutil.copytree(TEMPLATE, head)
    (head / "ledgerline" / "scratch.py").write_text("PATH = '/tmp/ledgerline/out.csv'\n")
    from precedent import checks
    r = p.review(checks.read_tree(str(TEMPLATE)), checks.read_tree(str(head)), "PR-1")
    assert r.verdict == "block" and "S02" in r.report


def test_mcp_supersede_refuses_unknown_missing_and_already_superseded(p):
    p.learn("Old", "Old rule.", decision_id="S01", status="active")
    saved = []
    stdin = io.StringIO("".join(json.dumps(r) + "\n" for r in (
        _call(1, "precedent_supersede", decision="S99", title="T", rule="R"),
        _call(2, "precedent_supersede", decision="S01"),
        _call(3, "precedent_supersede", decision="S01", title="New", rule="New rule.",
              ban="/tmp/x"),
        _call(4, "precedent_supersede", decision="S01", title="Again", rule="Again."),
        _call(5, "precedent_supersede", decision="D05", title="T", rule="R", id="S02"))))
    stdout = io.StringIO()
    mcp_server.serve(p, stdin, stdout, after_call=saved.append)
    out = [json.loads(line)["result"] for line in stdout.getvalue().splitlines()]
    texts = [o["content"][0]["text"] for o in out]
    assert out[0]["isError"] and "unknown decision S99" in texts[0]
    assert out[1]["isError"] and "needs title, rule" in texts[1]
    assert "isError" not in out[2] and p.ledger.decision("S02")["ban"] == ["/tmp/x"]
    assert out[3]["isError"] and "already superseded by S02" in texts[3]
    assert out[4]["isError"] and "S02 already exists" in texts[4]
    assert len(saved) == 1                                 # only the successful call
    assert p.ledger.decision("D05")["status"] == "active"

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


def test_the_meko_tools_and_mcp_tools_the_documents_count_are_the_ones_the_code_calls():
    """docs/MEKO_USAGE.md lists every Meko tool the shipped code calls and states how many; docs/ARCHITECTURE.md and
    integrations/README.md name Precedent's own MCP tools. Both are compared with the code."""
    import re
    from pathlib import Path
    from precedent import fake_meko
    root = Path(__file__).resolve().parent.parent
    known = {n[1:] for n in dir(fake_meko.FakeMeko) if re.fullmatch(
        r"_(datapack|project|knowledgebase|memory|context|conversation|artifact|selflearning|amp|track)_[a-z_]+", n)}
    known |= {"amp_core_budget", "amp_cluster_list", "amp_cluster_create", "amp_compute_list", "datapack_create",
              "project_list", "project_create", "project_describe", "project_add_datapack", "datapack_search",
              "selflearning_status", "selflearning_query_log", "selflearning_verify", "knowledgebase_document_status",
              "knowledgebase_upload_document", "artifact_put", "track_token_usage", "conversation_list"}
    code = "\n".join(p.read_text(encoding="utf-8") for d in ("precedent", "bench", "demo") for p in sorted((root / d).glob("*.py"))
                     if p.name != "fake_meko.py")
    called = {t for t in known if re.search(rf"[\"']{t}[\"']", code)}
    usage = (root / "docs" / "MEKO_USAGE.md").read_text(encoding="utf-8")
    table = usage[usage.index("## Coverage"):usage.index("distinct Meko tools are called")]
    listed = {t for row in table.splitlines() if row.startswith("|") for t in re.findall(r"`([a-z_]+)`", row.split("|")[2])}
    listed = {t for t in listed if t in known or re.fullmatch(      # tool names, not parameters such as `reasoning`
        r"(datapack|project|knowledgebase|memory|context|artifact|selflearning|amp)_[a-z_]+", t)}
    assert listed == called, (sorted(listed - called), sorted(called - listed))
    assert f"{len(called)} distinct Meko tools are called by the shipped code" in " ".join(usage.split())
    details = (root / "docs" / "DETAILS.md").read_text(encoding="utf-8")
    assert f"{len(called)} Meko MCP tools are called by the shipped code" in details
    from precedent import mcp_server
    own = [t["name"] for t in mcp_server.TOOLS]
    arch = (root / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")
    words = "zero one two three four five six seven eight nine ten".split()
    assert f"{words[len(own)]} MCP tools over stdio" in arch
    for doc in (arch, (root / "integrations" / "README.md").read_text(encoding="utf-8")):
        for name in own:
            assert f"`{name}`" in doc, name
    for part in ("## Meko owns the supersession record", "## The recall", "## Datapacks", "<!-- quota:start -->"):
        assert part in usage, part
    for part in ("Supersession record", "### recall (after a reversal)", "recall_items", "precedent-recall"):
        assert part in arch, part
