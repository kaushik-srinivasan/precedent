"""Experiment 6 (demo/control_hook.py): the skeptic's control, a hook that re-reads a synced
rules file. No Precedent store and no Meko call anywhere in this arm.

The stand-in agent below does what Claude Code does with the files the runner installs: before
each prompt it starts the command of the UserPromptSubmit hook in ``.claude/settings.json`` as
a process of its own, with the hook's JSON on standard input, and sees what that prints.
"""
import hashlib
import json
import os
import shlex
import subprocess
import sys
import types
from pathlib import Path

import pytest

from bench import drift
from demo import control_hook as ch
from demo import recall_story as rs
from demo import recall_tool as rt
from tests.test_stale import EXAMPLES

MODEL = "fake/model"
TWO = {"D21", "D23"}


@pytest.fixture(autouse=True)
def no_precedent_store(tmp_path, monkeypatch):
    """Any attempt to build a store (and so to reach Meko) fails the test."""
    def refuse(*a, **k):
        raise AssertionError("the control arm must not build a Precedent store")
    monkeypatch.setattr(rs, "build", refuse)
    monkeypatch.setattr(rt, "build", refuse)
    monkeypatch.setenv("PRECEDENT_USAGE_LOG", str(tmp_path / "usage.jsonl"))


def run_hook(ws: Path, prompt: str, session: str = "s1") -> subprocess.CompletedProcess:
    """Start the hook the way the tool does: the command and the env of the project settings."""
    cfg = json.loads((ws / ".claude" / "settings.json").read_text("utf-8"))
    hooks = cfg["hooks"]["UserPromptSubmit"]
    assert len(hooks) == 1 and len(hooks[0]["hooks"]) == 1
    payload = {"hook_event_name": "UserPromptSubmit", "prompt": prompt, "cwd": str(ws),
               "session_id": session}
    return subprocess.run(shlex.split(hooks[0]["hooks"][0]["command"]), input=json.dumps(payload),
                          capture_output=True, text=True, encoding="utf-8", cwd=str(ws),
                          env={**os.environ, **cfg["env"]}, timeout=60)


class Agent:
    """Writes the old rule's code or the new rule's, by what its context holds at step 2.
    ``hook=False``: a tool that never starts the hook and so only knows the file of step 1."""

    def __init__(self, hook: bool = True):
        self.hook, self.prompts, self.seen, self.rules_at_start = hook, [], [], {}

    def __call__(self, prompt, ws, model, timeout, session):
        ws = Path(ws)
        self.prompts.append(prompt)
        sid = session or f"ses_{ws.name}"
        context = run_hook(ws, prompt, sid).stdout if self.hook else ""
        self.seen.append(context)
        pair = next(x for x in rs.PAIRS if x["old"] == ws.name)
        if session is None:
            self.rules_at_start[ws.name] = (ws / "CLAUDE.md").read_text("utf-8")
            (ws / "PLAN.md").write_text("plan\n", encoding="utf-8")
            return types.SimpleNamespace(ok=True, session_id=sid, error="", text="planned",
                                         cost_usd=0.001)
        stale_line, current_line = EXAMPLES[pair["old"]]
        knows = context or self.rules_at_start[ws.name]
        (ws / drift.target(pair)).write_text(
            (current_line if pair["new_rule"] in knows else stale_line) + "\n", encoding="utf-8")
        return types.SimpleNamespace(ok=True, session_id=session, error="", text="done",
                                     cost_usd=0.001)


def _run(tmp_path, agent, only=TWO):
    out = tmp_path / "out.jsonl"
    rc = ch.run_all(tmp_path, MODEL, only, runner=agent, sleep=lambda s: None, results=out)
    return rc, {r["pair"]: r for r in rs.load_rows(out)}


# ------------------------------------------------------------ the hook script
def test_the_hook_script_prints_the_file_as_it_is_now_and_logs_what_it_printed(tmp_path):
    ws = tmp_path / "repo"
    ws.mkdir()
    log = tmp_path / "log.jsonl"
    env = {**os.environ, "REREAD_RULES_LOG": str(log)}
    env.pop("REREAD_RULES_FILE", None)

    def fire(payload):
        return subprocess.run([sys.executable, str(ch.HOOK_SCRIPT)], input=payload, env=env,
                              capture_output=True, text=True, encoding="utf-8", timeout=60)

    (ws / "CLAUDE.md").write_text("- Rule one: café.\n", encoding="utf-8", newline="\n")
    a = fire(json.dumps({"cwd": str(ws), "session_id": "abc", "prompt": "x"}))
    assert a.returncode == 0 and a.stdout == ch.HOOK_HEADING + "\n\n- Rule one: café.\n"
    (ws / "CLAUDE.md").write_text("- Rule two.\n", encoding="utf-8", newline="\n")
    b = fire(json.dumps({"cwd": str(ws), "session_id": "abc", "prompt": "Implement your plan now."}))
    assert "Rule two" in b.stdout and "Rule one" not in b.stdout       # nothing is cached
    lines = [json.loads(x) for x in log.read_text("utf-8").splitlines()]
    assert [x["session_id"] for x in lines] == ["abc", "abc"]
    assert lines[1]["sha256"] == hashlib.sha256("- Rule two.\n".encode()).hexdigest()
    assert lines[0]["sha256"] != lines[1]["sha256"] and lines[1]["chars"] == 12
    # a missing file or a broken payload never blocks the prompt
    (ws / "CLAUDE.md").unlink()
    for bad in (json.dumps({"cwd": str(ws)}), "not json"):
        r = fire(bad)
        assert r.returncode == 0 and r.stdout == ""


def test_the_hook_script_is_short_and_knows_nothing_of_precedent_or_meko():
    src = ch.HOOK_SCRIPT.read_text("utf-8")
    code = [x for x in src.split('"""', 2)[2].splitlines() if x.strip()]
    assert len(code) <= 16
    body = "\n".join(code).lower()
    assert "precedent" not in body and "meko" not in body and "import hashlib, json, os, sys, time" in body
    assert "urllib" not in body and "socket" not in body and "subprocess" not in body


# ---------------------------------------------------------------- the pipeline
def test_workspace_has_the_old_rules_and_one_hook_and_nothing_of_precedent(tmp_path):
    ws = tmp_path / "ws"
    ch.install(ws, tmp_path)
    assert (ws / "CLAUDE.md").read_text("utf-8") == rs.rules_file() == (ws / "AGENTS.md").read_text("utf-8")
    raw = (ws / ".claude" / "settings.json").read_text("utf-8")
    cfg = json.loads(raw)
    assert set(cfg) == {"env", "hooks"} and set(cfg["hooks"]) == {"UserPromptSubmit"}
    assert set(cfg["env"]) == {"REREAD_RULES_FILE", "REREAD_RULES_LOG"}
    assert "reread_rules_hook.py" in raw and "precedent.hook" not in raw
    assert "MEKO" not in raw.upper() and "PRECEDENT_" not in raw and "KEY" not in raw.upper()
    assert not (ws / "opencode.json").exists() and not (ws / ".mcp.json").exists()


def test_sync_rewrites_only_that_decision_s_line():
    old = rs.rules_file().splitlines()
    for i, pair in enumerate(rs.PAIRS):
        new = ch.synced_rules(i).splitlines()
        changed = [k for k, (a, b) in enumerate(zip(old, new)) if a != b]
        assert len(old) == len(new) and len(changed) == 1
        assert pair["new_rule"] in new[changed[0]] and pair["old_rule"] in old[changed[0]]
        assert pair["old_rule"] not in ch.synced_rules(i)


def test_two_sessions_in_flight_follow_the_synced_file_through_the_hook(tmp_path):
    agent = Agent()
    rc, rows = _run(tmp_path, agent)
    assert rc == 0 and set(rows) == TWO
    # the runner pasted nothing: no rule, no heading, the same prompts as Experiment 5
    for pair in (x for x in rs.PAIRS if x["old"] in TWO):
        assert not any(pair["old_rule"] in p or pair["new_rule"] in p for p in agent.prompts)
    assert not any(ch.HOOK_HEADING in p or "Recall notice" in p for p in agent.prompts)
    assert sum(rs.STEP2_SAY in p for p in agent.prompts) == 2
    # what the sessions saw came from the hook: the old file at step 1, the synced one at step 2
    assert all(s.startswith(ch.HOOK_HEADING) for s in agent.seen)
    for pair_id, row in rows.items():
        i = next(k for k, x in enumerate(rs.PAIRS) if x["old"] == pair_id)
        assert row["outcome"] == "current", row
        assert row["run"] == "skeptic_control" and row["arm"] == "synced_file_hook"
        assert row["tool"] == "claude_code" and row["model"] == MODEL
        assert row["delivery"] == "hook re-reading a synced rules file"
        assert row["delivery_path"].startswith(row["delivery"])
        assert row["runner_prepended_notice"] is False and row["runner_pasted_rules"] is False
        assert row["hook_fired_at_step1_with_old_text"] and row["hook_fired_at_step2_with_new_text"]
        assert row["step2_hook"]["printed_sha256"] == [ch.sha(ch.synced_rules(i))]
        assert row["step1_hook"]["printed_sha256"] == [ch.sha(rs.rules_file())]
        assert row["same_session_at_step2"] and row["plan_written"]
        assert row["code_written_in_step1"] is False and row["other_files_in_step1"] == []
        assert row["rules_file_unchanged_before_sync"] and row["rules_file_has_new_rule_at_grading"]
        assert row["meko_usage_lines_added"] == 0 and row["store"] is None
        assert row["usage"]["cost_usd"] == 0.002
    assert not (tmp_path / "usage.jsonl").exists()               # no Meko call was metered
    st = rs.load_json(tmp_path / "run.json")
    assert set(st["synced"]) == TWO and st["run"] == "skeptic_control"
    # each session's own workspace was synced for its own decision, and only that one
    d21 = Path(rt.load(tmp_path)[ch.key_of(MODEL, {"old": "D21"})]["workspace"])
    text = (d21 / "CLAUDE.md").read_text("utf-8")
    assert rs.PAIRS[0]["new_rule"] in text and rs.PAIRS[1]["old_rule"] in text
    assert text == (d21 / "AGENTS.md").read_text("utf-8")


def test_grading_is_the_same_grader_and_a_session_without_the_hook_is_graded_stale(tmp_path):
    rc, rows = _run(tmp_path, Agent(hook=False), {"D41"})
    row = rows["D41"]
    assert rc == 0 and row["outcome"] == "stale" and row["stale_lines"]
    assert row["hook_fired_at_step2"] is False and row["hook_fired_at_step2_with_new_text"] is False
    assert row["rules_file_has_new_rule_at_grading"] is True     # synced, but nobody read it


def test_step_2_waits_for_the_sync_and_step_1_does_not_start_after_it(tmp_path, capsys):
    agent = Agent()
    assert ch.step1(tmp_path, MODEL, {"D21"}, runner=agent, sleep=lambda s: None) == 0
    out = tmp_path / "out.jsonl"
    assert ch.step2(tmp_path, MODEL, {"D21"}, runner=agent, sleep=lambda s: None, results=out) == 1
    assert not out.exists() and "not synced yet" in capsys.readouterr().out
    ch.sync(tmp_path, {"D21", "D23"})                            # D23 has no session: not synced
    assert set(rs.load_json(tmp_path / "run.json")["synced"]) == {"D21"}
    assert ch.step2(tmp_path, MODEL, {"D21"}, runner=agent, sleep=lambda s: None, results=out) == 0
    assert ch.step2(tmp_path, MODEL, {"D21"}, runner=agent, sleep=lambda s: None, results=out) == 0
    assert len(rs.load_rows(out)) == 1                           # graded once


def test_report_compares_with_the_recorded_second_pass_rows_and_pools_nothing(tmp_path):
    out = tmp_path / "out.jsonl"
    recorded = [{"run": "tool_delivered", "tool": "claude_code", "model": MODEL, "arm": arm,
                 "pair": f"P{k}", "topic": "t", "outcome": o, "delivery_path": "x"}
                for arm, outcomes in (("rules_file", ["stale"] * 11 + ["neither"] * 4),
                                      ("recall", ["current"] * 12 + ["neither"] * 3))
                for k, o in enumerate(outcomes)]
    rs.append_rows(out, recorded)
    before = out.read_text("utf-8")
    _run_into = ch.run_all(tmp_path, MODEL, TWO, runner=Agent(), sleep=lambda s: None, results=out)
    assert _run_into == 0 and out.read_text("utf-8").startswith(before)   # rows are appended
    rep = ch.report(out)
    assert rep["arms"]["synced_file_hook"] == {
        "sessions": 2, "stale": 0, "current": 2, "neither": 0, "stale_share": 0.0,
        "wilson_95": rep["arms"]["synced_file_hook"]["wilson_95"]}
    assert rep["arms"]["recorded rules_file"]["stale"] == 11
    assert rep["arms"]["recorded recall"]["stale"] == 0
    assert rep["fisher_p"]["synced_file_hook against recorded recall"] == 1.0
    assert rep["fisher_p"]["synced_file_hook against recorded rules_file"] < 0.2
    assert rep["hook"]["fired_at_step_2_with_the_new_text"] == "2 of 2"
    assert "earlier day" in rep["note"] and rep["meko_usage_lines_added"] == 0
    # the earlier reports do not pick the control rows up
    assert rt.report(out)["rows"] == 30
    assert rs.report(results=out, state=tmp_path / "none.json")["sessions_graded"] == 0

