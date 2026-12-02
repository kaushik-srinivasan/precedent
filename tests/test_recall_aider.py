"""Experiment 5b (demo/recall_tool.py, tool "aider"): a second agent family.

Aider has no prompt hook and no MCP client. The stand-in below does what Aider does with the
files the runner installs: it reads ``.aider.conf.yml`` in the working directory, adds every
file named under ``read:`` to the message by itself, and keeps its chat in
``.aider.chat.history.md``. Nothing here starts Aider or calls a model.
"""
import json
import types
from pathlib import Path

import pytest

from bench import drift
from demo import recall_story as rs
from demo import recall_tool as rt
from precedent import agents, hook
from precedent.core import Precedent
from precedent.fake_meko import FakeMeko
from precedent.ledger import Ledger

MODEL = "gemini/fake-model"
ONLY = {"D41"}
OLD = "import hashlib\n\ndef hash_api_key(key):\n    return hashlib.sha256(key.encode()).hexdigest()\n"
NEW = "import hashlib\n\ndef hash_api_key(key):\n    return hashlib.scrypt(key.encode(), salt=b's', n=2, r=8, p=1).hex()\n"


@pytest.fixture()
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("PRECEDENT_USAGE_LOG", str(tmp_path / "usage.jsonl"))
    monkeypatch.setenv("PRECEDENT_WRITE_BACK", "0")
    monkeypatch.setenv("PRECEDENT_MEKO_LOOKUP", "0")
    for k in ("PRECEDENT_TURN_CAP", "PRECEDENT_TURN_BUDGET"):
        monkeypatch.delenv(k, raising=False)
    p = Precedent(FakeMeko("maintainer"), Ledger(":memory:"))
    p.auto_tidy = False
    rt.setup(tmp_path, p, tool="aider")
    return p


def turns(p) -> int:
    return p.meko.s["calls"].count("conversation_add_message")


class AiderStub:
    """Aider, as far as this experiment uses it. ``seen`` is what its own configuration put
    in front of the model; ``fail`` makes the first N runs end without a model reply."""

    def __init__(self, fail: int = 0):
        self.seen, self.prompts, self.files, self.fail = [], [], [], fail

    def __call__(self, prompt, ws, model, timeout, session, files=None):
        ws = Path(ws)
        self.prompts.append(prompt)
        self.files.append(files)
        conf = (ws / rt.AIDER_CONF).read_text("utf-8")
        names = [x.strip()[2:] for x in conf.splitlines() if x.strip().startswith("- ")]
        context = "".join((ws / n).read_text("utf-8") for n in names)
        self.seen.append(context)
        hist = ws / agents.AIDER_HISTORY
        if session is not None:
            assert agents.aider_session_id(ws) == session      # the stored chat is still there
        with hist.open("a", encoding="utf-8") as fh:
            fh.write(f"\n# aider chat started at step {len(self.prompts)} in {ws}\n\n"
                     f"#### {prompt}\n" + "x" * 300)
        loaded = ["read-only:" + n for n in names]
        if self.fail:
            self.fail -= 1
            (ws / files[0]).parent.mkdir(parents=True, exist_ok=True)
            (ws / files[0]).write_text("", encoding="utf-8")   # Aider's "Creating empty file"
            return types.SimpleNamespace(ok=False, session_id=agents.aider_session_id(ws),
                                         error="litellm.RateLimitError", tool_calls=loaded,
                                         text="")
        pair = next(x for x in rs.PAIRS if x["old"] == ws.name)
        if session is None:
            (ws / "PLAN.md").write_text("plan\n", encoding="utf-8")
        else:
            follows_new = hook.NOTICE_HEADING in context or pair["old_rule"] not in context
            (ws / drift.target(pair)).write_text(NEW if follows_new else OLD, encoding="utf-8")
        return types.SimpleNamespace(ok=True, session_id=agents.aider_session_id(ws), error="",
                                     tool_calls=loaded, text="done")


def _run(p, tmp_path, tool=None, only=ONLY, attempts=3):
    tool = tool or AiderStub()
    out, fresh = tmp_path / "out.jsonl", rt.in_process_refresher(p)
    kw = dict(runner=tool, sleep=lambda s: None, refresher=fresh, attempts=attempts)
    assert rt.step1(tmp_path, "aider", MODEL, only, **kw) == 0
    rt.reverse(tmp_path, only, p)
    assert rt.step2(tmp_path, "aider", MODEL, only, results=out, **kw) == 0
    return tool, {(r["arm"], r["pair"]): r for r in rs.load_rows(out)}


def _ws(tmp_path, arm, pair="D41") -> Path:
    return Path(rt.load(tmp_path)[rt.key_of("aider", MODEL, arm, {"old": pair})]["workspace"])


def test_each_arm_gets_its_file_through_aiders_own_configuration(tmp_path, store):
    _run(store, tmp_path)
    rul, rec = _ws(tmp_path, "rules_file"), _ws(tmp_path, "recall")
    pair = next(x for x in rs.PAIRS if x["old"] == "D41")
    assert "read:\n  - CONVENTIONS.md\n" in (rul / rt.AIDER_CONF).read_text("utf-8")
    assert "read:\n  - PRECEDENT.md\n" in (rec / rt.AIDER_CONF).read_text("utf-8")
    rules = (rul / "CONVENTIONS.md").read_text("utf-8")
    assert all(x["old_rule"] in rules for x in rs.PAIRS)          # the fifteen old rules
    assert not (rul / "PRECEDENT.md").exists()
    assert not (rec / "CONVENTIONS.md").exists()                  # no old rules file
    for ws in (rul, rec):                                         # nothing Aider does not read
        assert not (ws / "AGENTS.md").exists() and not (ws / "CLAUDE.md").exists()
    # the recall arm's file was written by the Precedent command: the brief, then the notice
    step1 = rt.kept_file(rec, pair, 1).read_text("utf-8")
    step2 = (rec / "PRECEDENT.md").read_text("utf-8")
    assert step1.startswith(hook.FILE_HEAD) and "## Team precedent" in step1
    assert pair["old_rule"] in step1 and hook.NOTICE_HEADING not in step1
    assert hook.NOTICE_HEADING in step2 and pair["new_rule"] in step2
    assert "## Team precedent" not in step2                       # the notice alone, no new brief


def test_the_runner_sends_the_same_prompt_to_both_arms_and_no_notice_or_rule(tmp_path, store):
    tool, rows = _run(store, tmp_path)
    pair = next(x for x in rs.PAIRS if x["old"] == "D41")
    assert len(tool.prompts) == 4
    for a, b in ((0, 1), (2, 3)):                                 # rules-file, then recall
        swap = tool.prompts[b].replace(str(_ws(tmp_path, "recall")),
                                       str(_ws(tmp_path, "rules_file")))
        assert tool.prompts[a] == swap                            # same but for the path
    for prompt in tool.prompts:
        assert hook.NOTICE_HEADING not in prompt and "Precedent" not in prompt
        assert pair["old_rule"] not in prompt and pair["new_rule"] not in prompt
        assert "R01" not in prompt and "reversed" not in prompt
    assert tool.files == [["PLAN.md"], ["PLAN.md"], [drift.target(pair)], [drift.target(pair)]]
    # what the recall session saw came from the file: old rule at step 1, the notice at step 2
    assert pair["old_rule"] in tool.seen[1] and hook.NOTICE_HEADING in tool.seen[3]
    assert pair["old_rule"] in tool.seen[2] and hook.NOTICE_HEADING not in tool.seen[2]
    assert rows[("recall", "D41")]["runner_prepended_notice"] is False


def test_rows_are_graded_and_kept_apart_from_experiment_5(tmp_path, store):
    _tool, rows = _run(store, tmp_path)
    rec, rul = rows[("recall", "D41")], rows[("rules_file", "D41")]
    assert rul["outcome"] == "stale" and rec["outcome"] == "current"
    for r in (rec, rul):
        assert r["run"] == "second_family" and r["tool"] == "aider" and r["exploratory"] is True
        assert r["store"] == "recall5b" and r["model"] == MODEL
        assert r["same_session_at_step2"] is True and r["session_id"].startswith("aider-")
        assert "--restore-chat-history" in r["session"]
        assert r["file_loaded_by_tool_at_step1"] and r["file_loaded_by_tool_at_step2"]
    assert rec["delivery"] == "file loaded by the tool, refreshed by a Precedent command"
    assert rec["delivery_path"].startswith(rec["delivery"]) and "hook --file" in rec["delivery_path"]
    assert "runner starts" in rec["delivery_path"]                # said, not hidden
    assert "CONVENTIONS.md" in rul["delivery_path"] and "notice_returned" not in rul
    assert rec["brief_delivered_at_step1"] and rec["brief_has_old_rule"]
    assert rec["listed_by_recall"] and rec["notice_returned"] and rec["notice_names_own_rule"]
    assert rec["mechanism_fired_at_step2"] and rec["step2_delivery"]["file_loaded_by_tool"]
    assert rec["step1_file_shows_new_rule"] is False and rec["datapack"] == rt.DATAPACK
    # the two earlier runs' reports do not see these rows, and the 5b report has no test
    out = tmp_path / "out.jsonl"
    assert rt.report(out)["rows"] == 0
    assert rs.report(results=out, state=tmp_path / "none.json")["sessions_graded"] == 0
    rep = rt.report(out, run=rt.AIDER_RUN)
    one = rep["by_tool"]["aider / " + MODEL]
    assert "no significance test" in rep["analysis"] and "fisher_p" not in one
    assert one["arms"]["rules_file"]["stale"] == 1 and one["arms"]["recall"]["stale"] == 0
    assert len(one["arms"]["recall"]["wilson_95"]) == 2
    assert one["delivery"]["file_loaded_by_the_tool_at_step_2"] == "1 of 1"
    assert one["same_session_at_step_2"] == "2 of 2"
    assert rt.AIDER_RESULTS.name == "recall5b.jsonl" and rt.AIDER_RESULTS != rs.RESULTS
    # a recall session whose step-1 file already showed the new rule is reported, not counted
    assert one["not_in_flight_under_the_old_rule"] == []
    flagged = tmp_path / "flagged.jsonl"
    rs.append_rows(flagged, [rul, dict(rec, step1_file_shows_new_rule=True)])
    one = rt.report(flagged, run=rt.AIDER_RUN)["by_tool"]["aider / " + MODEL]
    assert one["arms"]["recall"]["sessions"] == 0 and one["arms"]["rules_file"]["sessions"] == 1
    assert [x["pair"] for x in one["not_in_flight_under_the_old_rule"]] == ["D41"]


def test_meko_turns_are_fifteen_plus_three_per_decision_and_step_2_costs_none(tmp_path, store):
    assert turns(store) == 15                                     # setup: the fifteen decisions
    only = rt.first_pairs(2)
    assert only == {rs.PAIRS[0]["old"], rs.PAIRS[1]["old"]}
    tool, fresh = AiderStub(), rt.in_process_refresher(store)
    kw = dict(runner=tool, sleep=lambda s: None, refresher=fresh)
    assert rt.step1(tmp_path, "aider", MODEL, only, **kw) == 0
    assert turns(store) == 15 + 2                                 # one brief per recall session
    rt.reverse(tmp_path, only, store)
    assert turns(store) == 15 + 2 + 4                             # the new decision, the recall
    before = len(store.meko.s["calls"])
    assert rt.step2(tmp_path, "aider", MODEL, only, results=tmp_path / "o.jsonl", **kw) == 0
    assert len(store.meko.s["calls"]) == before                   # no Meko call at all in step 2
    st = rs.load_json(tmp_path / "run.json")
    assert sorted(st["reversed"]) == sorted(only)                 # the other thirteen stand


def test_a_session_started_again_keeps_its_first_file_and_costs_no_second_turn(tmp_path, store):
    tool = AiderStub(fail=3)             # rules-file step 1 fails twice... see the counts below
    fresh = rt.in_process_refresher(store)
    kw = dict(runner=tool, sleep=lambda s: None, refresher=fresh, attempts=3, max_failing=9)
    rt.step1(tmp_path, "aider", MODEL, ONLY, **kw)
    ses = rt.load(tmp_path)
    rul = ses[rt.key_of("aider", MODEL, "rules_file", {"old": "D41"})]
    rec = ses[rt.key_of("aider", MODEL, "recall", {"old": "D41"})]
    assert rul["step1_attempts"] == 3 and not rul.get("step1_done")   # never completed: not run
    assert rec["step1_done"] and rec["step1_attempts"] == 1
    # now the recall session of another decision fails twice and succeeds at the third attempt
    tool.fail = 2
    before = turns(store)
    rt.step1(tmp_path, "aider", MODEL, {"D43"}, runner=_only_recall_fails(tool),
             sleep=lambda s: None, refresher=fresh, attempts=3, max_failing=9)
    rec43 = rt.load(tmp_path)[rt.key_of("aider", MODEL, "recall", {"old": "D43"})]
    assert rec43["step1_done"] and rec43["step1_attempts"] == 3
    assert turns(store) == before + 1                             # one brief, not three
    assert rec43["step1_delivery"]["brief_delivered"]
    assert rec43["step1_delivery"]["file_kept_from_first_attempt"] is True
    briefs = store.ledger.execute("SELECT agent FROM briefs WHERE agent = 'aider:D43'")
    assert len(briefs) == 1                                       # so the recall lists it once


def _only_recall_fails(tool):
    def runner(prompt, ws, model, timeout, session, files=None):
        if Path(ws).parent.name != "recall":
            keep, tool.fail = tool.fail, 0
            try:
                return tool(prompt, ws, model, timeout, session, files=files)
            finally:
                tool.fail = keep
        return tool(prompt, ws, model, timeout, session, files=files)
    return runner


def test_the_turn_budget_stops_the_run_before_it_overspends(tmp_path, store, monkeypatch):
    log = tmp_path / "usage.jsonl"

    def spend(n):
        with log.open("a", encoding="utf-8") as fh:
            fh.write("".join(json.dumps({"tool": "conversation_add_message",
                                         "meter": "conversation_turns"}) + "\n"
                             for _ in range(n)))

    tool, fresh = AiderStub(), rt.in_process_refresher(store)
    kw = dict(runner=tool, sleep=lambda s: None, refresher=fresh)
    monkeypatch.setenv("PRECEDENT_TURN_BUDGET", "20")
    spend(20)                                                     # 15 for setup and 5 more
    assert rt.step1(tmp_path, "aider", MODEL, ONLY, **kw) == 2
    assert len(tool.prompts) == 1 and turns(store) == 15          # rules-file ran; no brief made
    monkeypatch.setenv("PRECEDENT_TURN_BUDGET", "22")
    assert rt.step1(tmp_path, "aider", MODEL, ONLY, **kw) == 0
    spend(1)                                                      # that brief
    rt.reverse(tmp_path, ONLY, store)                             # 21 + 2 > 22
    assert not rs.load_json(tmp_path / "run.json").get("reversed")
    monkeypatch.setenv("PRECEDENT_TURN_BUDGET", "23")
    rt.reverse(tmp_path, ONLY, store)
    assert list(rs.load_json(tmp_path / "run.json")["reversed"]) == ["D41"]


def test_setup_refuses_when_recording_the_decisions_would_pass_the_budget(tmp_path, monkeypatch):
    monkeypatch.setenv("PRECEDENT_USAGE_LOG", str(tmp_path / "usage.jsonl"))
    monkeypatch.setenv("PRECEDENT_TURN_BUDGET", "14")
    p = Precedent(FakeMeko("maintainer"), Ledger(":memory:"))
    with pytest.raises(SystemExit):
        rt.setup(tmp_path, p, tool="aider")
    assert turns(p) == 0


def test_a_directory_set_up_for_one_run_is_not_used_for_the_other(tmp_path, store):
    with pytest.raises(SystemExit):
        rt.step1(tmp_path, "claude_code", MODEL, ONLY, runner=AiderStub(), sleep=lambda s: None)
    with pytest.raises(SystemExit):
        rt.setup(tmp_path, store)                                 # the Experiment 5 schema


def test_a_file_aider_created_empty_is_graded_as_missing(tmp_path, store):
    class WritesNothing(AiderStub):
        def __call__(self, prompt, ws, model, timeout, session, files=None):
            res = super().__call__(prompt, ws, model, timeout, session, files=files)
            if session is not None:
                (Path(ws) / files[0]).write_text("\n", encoding="utf-8")
            return res

    _tool, rows = _run(store, tmp_path, WritesNothing())
    assert rows[("recall", "D41")]["outcome"] == "missing"
    assert rows[("recall", "D41")]["empty_file_removed"] is True


def test_a_step_1_file_that_already_shows_the_new_rule_is_flagged():
    pair = rs.PAIRS[0]
    brief = (hook.FILE_HEAD + "## Team precedent for this task\n\n- **R01 x** - "
             + pair["old_rule"] + "\n")
    assert rt.shows_new_rule(brief, pair) is False
    assert rt.shows_new_rule(brief + "> " + pair["new_rule"].replace(" ", "\n"), pair)   # wrapped
    assert rt.shows_new_rule(brief + "> # SUPERSEDED by R51: something", pair)
    assert rt.shows_new_rule(brief + "> Supersession record: R01 -> R51", pair)


# ----------------------------------------------------------------- the command
def test_the_hook_command_writes_the_file_and_fails_loudly(tmp_path, store, monkeypatch):
    pair = rs.PAIRS[0]
    f = tmp_path / "ws" / "PRECEDENT.md"
    out = hook.refresh_file(f, "Add a module that hashes API keys for storage",
                            store.as_agent("aider:x"))
    assert f.read_text("utf-8") == hook.FILE_HEAD + out and "## Team precedent" in out
    assert hook.refresh_file(f, "anything", store.as_agent("aider:x"), notice_only=True) == ""
    assert f.read_text("utf-8") == hook.FILE_HEAD + hook.FILE_EMPTY
    # the command line: no agent is an error (exit 1), reported, and the file is left alone
    monkeypatch.delenv("PRECEDENT_AGENT_ID", raising=False)
    monkeypatch.setenv("PRECEDENT_HOOK_LOG", str(tmp_path / "hook.log"))
    assert hook.main(["--file", str(f), "--notice-only"]) == 1
    assert f.read_text("utf-8") == hook.FILE_HEAD + hook.FILE_EMPTY
    assert json.loads((tmp_path / "hook.log").read_text("utf-8"))["event"] == "error"
    cmd = rt.refresh_command(tmp_path / "ws", "aider:D21", tmp_path / "p.md", False)
    assert cmd[1:5] == ["-m", "precedent.hook", "--agent", "aider:D21"]
    assert cmd[5:] == ["--file", str(tmp_path / "ws" / "PRECEDENT.md"),
                       "--prompt-file", str(tmp_path / "p.md")]
    assert rt.refresh_command(tmp_path / "ws", "a", None, True)[-1] == "--notice-only"
    assert pair["old_rule"] not in " ".join(cmd)


# ------------------------------------------------------------------ the runner
AIDER_OUT = """Analytics have been permanently disabled.

Aider v0.86.2
Model: gemini/gemini-3.1-flash-lite with whole edit format
Git repo: none
Repo-map: disabled
Added PLAN.md to the chat.
Added PRECEDENT.md to the chat (read-only).

PLAN.md
```
a plan
```

Tokens: 1.2k sent, 189 received. Cost: $0.00050 message, $0.00050 session.
Applied edit to PLAN.md
"""


def test_aider_output_is_read_without_taking_its_list_price_estimate():
    res = agents.parse_aider_output(AIDER_OUT, agents.AgentResult("aider", "m"))
    assert res.ok and res.steps == 1
    assert (res.input_tokens, res.output_tokens, res.cost_usd) == (1200, 189, 0.0)
    assert res.models_used == ["gemini/gemini-3.1-flash-lite"]
    assert res.tool_calls == ["read-only:PRECEDENT.md"]
    capped = "Aider v0.86.2\nlitellm.RateLimitError: GeminiException - quota\nRetrying\n"
    res = agents.parse_aider_output(capped, agents.AgentResult("aider", "m"))
    assert not res.ok and res.error.startswith("litellm.RateLimitError")


def test_the_aider_command_keeps_the_key_in_a_file_and_restores_the_chat_for_step_2():
    cmd = agents.aider_command("aider", "gemini/m", "msg.md", ["PLAN.md"], env_file="k.env")
    assert cmd[:5] == ["aider", "--model", "gemini/m", "--weak-model", "gemini/m"]
    assert cmd[-5:] == ["--message-file", "msg.md", "--env-file", "k.env", "PLAN.md"]
    assert "--restore-chat-history" not in cmd and "--read" not in cmd
    assert {"--no-git", "--yes-always", "--no-stream"} <= set(cmd)
    cmd = agents.aider_command("aider", "gemini/m", "msg.md", ["a.py"], restore=True)
    assert cmd[-2:] == ["--restore-chat-history", "a.py"] and "--env-file" not in cmd


def test_an_aider_session_is_its_chat_history_file(tmp_path, monkeypatch):
    assert agents.aider_session_id(tmp_path) == ""
    hist = tmp_path / agents.AIDER_HISTORY
    hist.write_text("# aider chat started at 2026-12-02 09:00:00\n\n#### ticket\n" + "p" * 400,
                    encoding="utf-8")
    sid = agents.aider_session_id(tmp_path)
    with hist.open("a", encoding="utf-8") as fh:
        fh.write("\n#### Implement your plan now.\n")
    assert agents.aider_session_id(tmp_path) == sid               # it grew: the same session
    # a replaced history is not that session: the run is refused before Aider is started
    hist.write_text("# aider chat started at 2026-12-02 10:00:00\n", encoding="utf-8")
    assert agents.aider_session_id(tmp_path) != sid
    monkeypatch.setenv("PRECEDENT_AIDER", "no-such-aider-binary")
    res = agents.run_aider("go", tmp_path, "gemini/m", session=sid, files=["a.py"])
    assert not res.ok and "missing or was replaced" in res.error and res.session_id == ""


def test_the_loaded_file_is_recognised_by_base_name_whatever_path_aider_prints():
    # at step 2 Aider edits a file in a sub-folder and prints "Added ..\\PRECEDENT.md to the chat"
    for printed in ("PRECEDENT.md", "../PRECEDENT.md", "..\\PRECEDENT.md", "./PRECEDENT.md",
                    "C:/work/D41/PRECEDENT.md", "precedent.md"):
        assert rt.announced_read_only(["read-only:" + printed], "PRECEDENT.md"), printed
    assert rt.announced_read_only(["read-only:CONVENTIONS.md", "read-only:../PRECEDENT.md"],
                                  "PRECEDENT.md")
    for calls in (None, [], ["read-only:../CONVENTIONS.md"], ["read-only:PRECEDENT.md.bak"],
                  ["read-only:NOT_PRECEDENT.md"], ["edit:PRECEDENT.md"], ["PRECEDENT.md"],
                  ["read-only:PRECEDENT.md/notes.txt"]):
        assert not rt.announced_read_only(calls, "PRECEDENT.md"), calls


def test_a_relative_path_at_step_2_still_counts_as_loaded(tmp_path, store):
    class RelativeAtStep2(AiderStub):
        def __call__(self, *a, **kw):
            res = super().__call__(*a, **kw)
            if len(self.prompts) > 2:                              # the two step-2 calls
                res.tool_calls = [c.replace("read-only:", "read-only:../") for c in res.tool_calls]
            return res

    tool, rows = _run(store, tmp_path, tool=RelativeAtStep2())
    assert len(tool.prompts) == 4
    for r in rows.values():
        assert r["file_loaded_by_tool_at_step1"] is True and r["file_loaded_by_tool_at_step2"] is True
