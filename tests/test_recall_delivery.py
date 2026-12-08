"""A recall reaches agents that are already working, and stops once their work is fixed."""
from pathlib import Path

import pytest

from precedent import cli, hook, mcp_server
from precedent.meko import MekoError
from tests.test_recall import NEW_CODE, OLD_CODE, TASK, _p, _reverse

WORKFLOW = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "precedent-recall.yml"


def _briefed_then_reversed():
    p = _p()
    alice, bob = p.as_agent("codex:alice"), p.as_agent("agent:bob")
    alice.brief(TASK)
    _reverse(p)
    return p, alice, bob


def _states(p):
    return [r["state"] for r in p.ledger.execute("SELECT state FROM recall_items WHERE kind = 'session'")]


def _delivered(p):
    return p.ledger.execute("SELECT COUNT(*) AS n FROM events WHERE kind = 'recall_delivered'")[0]["n"]


def test_hook_puts_the_notice_first_once_with_a_brief_and_without_one():
    p, alice, _bob = _briefed_then_reversed()
    assert _delivered(p) == 0
    for prompt in ("continue", "/compact", TASK):
        out = hook.run({"prompt": prompt}, alice)
        assert out.startswith("## Recall notice\n\nK01 (")
        assert out.count("## Recall notice") == 1 and "New rule: Hash merchant API keys" in out
    assert "K02" in out and "Precedent brief" in out          # the last prompt also got its brief
    assert "Precedent brief" not in hook.run({"prompt": "continue"}, alice)
    assert _delivered(p) == 1 and _states(p) == ["notified"]  # recorded the first time only


def test_hook_gives_no_notice_to_an_agent_that_never_had_the_old_rule():
    _p_, _alice, bob = _briefed_then_reversed()
    assert hook.run({"prompt": "continue"}, bob) == ""
    assert "Recall notice" not in hook.run({"prompt": TASK}, bob)
    assert _delivered(_p_) == 0


def test_hook_delivers_the_notice_when_the_brief_fails(monkeypatch):
    _p_, alice, bob = _briefed_then_reversed()
    monkeypatch.setattr(type(alice), "brief", lambda *a, **k: (_ for _ in ()).throw(MekoError("down")))
    out = hook.run({"prompt": TASK}, alice)
    assert out.startswith("## Recall notice") and "K02" in out
    with pytest.raises(MekoError):                            # no notice: main() swallows it as before
        hook.run({"prompt": TASK}, bob)


def test_recall_ack_stops_the_notice_for_that_agent_only():
    p = _p()
    alice, carol = p.as_agent("codex:alice"), p.as_agent("cursor:carol")
    first = alice.brief(TASK)
    carol.brief(TASK)
    new = _reverse(p)
    assert p.recall_ack("codex:alice", recall_id="no-such-recall") == 0
    assert p.recall_ack("codex:alice", recall_id=new["recall"]["id"]) == 1
    assert p.recall_ack("codex:alice") == 0                   # nothing left to close
    assert p.recall_notice("codex:alice") is None
    assert p.recall_notice("someone-else", conversation_id=first.conversation_id) is None
    assert hook.run({"prompt": "continue"}, alice) == ""
    assert "Recall notice" not in alice.brief(TASK).text
    assert hook.run({"prompt": "continue"}, carol).startswith("## Recall notice")
    assert sorted(_states(p)) == ["fixed", "notified"]
    assert p.ledger.execute("SELECT agent FROM events WHERE kind = 'recall_acked'") == [
        {"agent": "codex:alice"}]


def test_a_passing_review_acks_and_a_blocked_review_does_not():
    p, alice, _bob = _briefed_then_reversed()
    blocked = p.review({}, {"ledgerline/keys.py": OLD_CODE}, "PR-7", author_agent="codex:alice")
    assert blocked.verdict == "block"
    assert _states(p) == ["notified"] and hook.run({"prompt": "continue"}, alice).startswith("## Recall notice")
    passed = p.review({}, {"ledgerline/keys.py": NEW_CODE}, "PR-7", author_agent="codex:alice")
    assert passed.verdict == "pass"
    assert _states(p) == ["fixed"] and p.recall_notice("codex:alice") is None
    assert hook.run({"prompt": "continue"}, alice) == ""


def test_mcp_ack_tool_and_delivery_record():
    p, alice, _bob = _briefed_then_reversed()
    assert "K01" in mcp_server.handle_tool(p, "precedent_recall_notice", {"agent": "codex:alice"})
    assert _delivered(p) == 0                                 # looked up for alice, not shown to her
    assert "K01" in mcp_server.handle_tool(alice, "precedent_recall_notice", {})
    assert _delivered(p) == 1
    assert "1 recall notice(s) closed for codex:alice" in mcp_server.handle_tool(
        alice, "precedent_recall_ack", {})
    assert mcp_server.handle_tool(alice, "precedent_recall_notice", {}) == "no recall applies"
    assert mcp_server.handle_tool(alice, "precedent_recall_ack", {}) == (
        "no open recall notice for codex:alice")
    assert "precedent_recall_ack" in [t["name"] for t in mcp_server.TOOLS]


def test_cli_recall_ack_offline(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("PRECEDENT_AGENT_ID", raising=False)
    assert cli.main(["--offline", "learn", "--id", "K01", "--active", "--title", "API keys are stored as SHA-256 hashes",
                     "--rule", "Store only hashlib.sha256(key).hexdigest() of a key.", "--scope", "ledgerline/*.py",
                     "--when", "code stores a merchant API key"]) == 0
    assert cli.main(["--offline", "--agent", "codex:alice", "brief", TASK]) == 0
    assert cli.main(["--offline", "supersede", "K01", "--title", "API keys are stored with scrypt",
                     "--rule", "Hash merchant API keys with hashlib.scrypt.", "--ban", r"hashlib\.sha256"]) == 0
    capsys.readouterr()
    assert cli.main(["--offline", "--agent", "codex:alice", "brief", TASK]) == 0
    assert capsys.readouterr().out.startswith("## Recall notice")
    assert cli.main(["--offline", "recall-ack", "--agent", "codex:alice"]) == 0
    assert "1 recall notice(s) closed for codex:alice" in capsys.readouterr().out
    assert cli.main(["--offline", "--agent", "codex:alice", "recall-ack"]) == 0   # the global flag works too
    assert "no open recall notice for codex:alice" in capsys.readouterr().out
    assert cli.main(["--offline", "--agent", "codex:alice", "brief", TASK]) == 0
    assert "Recall notice" not in capsys.readouterr().out


def test_recall_workflow_rechecks_open_pull_requests_and_sets_a_status():
    text = WORKFLOW.read_text(encoding="utf-8")
    for words in ("statuses: write", "contents: read", "pull-requests: read", "precedent-recall",
                  "precedent ledger import precedent-ledger.json", "workflow_dispatch",
                  "gh pr list --state open", "refs/pull/$number/head", "git worktree add",
                  "PROJECT_DIR: demo/ledgerline", "github.event_name == 'pull_request'",
                  'if [ -n "$PR_NUMBER" ]', "PR_SHA: ${{ github.event.pull_request.head.sha }}",
                  "types: [opened, synchronize, reopened]"):
        assert words in text
    assert "pull_request_target" not in text
    # values a pull request controls reach the script through the environment, never inline
    assert "${{" not in text.split("precedent ledger import precedent-ledger.json; fi", 1)[1]
    # cc24c: PyYAML is in the `dev` extra, so the YAML checks always run; a missing PyYAML is a failure, never a silent
    # early return (until cc24c the checks below were skipped wherever PyYAML was absent, and went stale unnoticed)
    try:
        import yaml
    except ImportError:
        pytest.fail("PyYAML is missing: install the dev extra (pip install -e .[dev]) so the workflow's YAML is checked")
    wf = yaml.safe_load(text)
    on = wf.get("on", wf.get(True))                           # YAML 1.1 reads the key `on` as true
    assert on["push"]["paths"] == ["precedent-ledger.json"] and "workflow_dispatch" in on
    # every pull request gets the status from the start, so it can be a required check
    assert on["pull_request"]["types"] == ["opened", "synchronize", "reopened"]
    # Precedent and the decisions always come from the default branch, never from the change
    checkout = wf["jobs"]["recall"]["steps"][0]["with"]
    assert checkout["ref"] == "${{ github.event.repository.default_branch }}"
    # cc24c: `checks: write` is needed: a blocked pull request also gets a failing check run (the step posts to
    # repos/{repo}/check-runs, as on pull request #7), besides the commit status. Without PyYAML this part was skipped,
    # so the expected set had not been updated when the check-run step was added.
    assert wf["permissions"] == {"contents": "read", "pull-requests": "read", "statuses": "write", "checks": "write"}
    assert "/check-runs" in text                              # the only reason for `checks: write`
    steps = wf["jobs"]["recall"]["steps"]
    assert "precedent review" in steps[-1]["run"] and "context=precedent-recall" in steps[-1]["run"]
