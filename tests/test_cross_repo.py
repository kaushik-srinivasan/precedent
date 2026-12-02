"""Experiment 7 (demo/cross_repo.py): a rule changed in one repository, work in another.

Everything here runs on the in-process stand-in for Meko and a stub agent that does what the
tool does with the files the runner installs. No Meko call, no model call, no real tool.
"""
import json
from pathlib import Path

import pytest

from bench import drift
from demo import control_hook as ch
from demo import cross_repo as cr
from demo import recall_story as rs
from demo import recall_tool as rt
from precedent import hook

MODEL = "fake/model"
TWO = {"D21", "D23"}


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("PRECEDENT_USAGE_LOG", str(tmp_path / "usage.jsonl"))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude-config"))
    for k in ("PRECEDENT_TURN_CAP", "PRECEDENT_TURN_BUDGET"):
        monkeypatch.delenv(k, raising=False)

    def refuse(*a, **k):
        raise AssertionError("a test must not build a real store")
    monkeypatch.setattr(cr.stale, "build", refuse)
    monkeypatch.setattr(rs, "headless", refuse)
    return tmp_path


@pytest.fixture(scope="module")
def shared():
    """The store as Experiment 1 left it: fifteen decisions, all reversed (built once)."""
    return cr.fake_store()


def turns(p) -> int:
    return p.meko.s["calls"].count("conversation_add_message")


def go(root, p, tool="claude_code", only=TWO, agent=None, **kw):
    cr.check(root, p, cr.Meter(p))
    agent = agent or cr.StubAgent(p, root / "claude-config")
    out = root / "out.jsonl"
    rc = cr.run(root, tool, MODEL, only, runner=agent, store=p, sleep=lambda s: None,
                refresher=rt.in_process_refresher(p), results=out, **kw)
    return rc, agent, {(r["arm"], r["pair"]): r for r in rs.load_rows(out)}


# --------------------------------------------------------------- repository B
def test_repository_b_has_the_old_rules_in_sync_with_each_other_and_no_new_rule(env, shared):
    st = cr.check(env, shared, cr.Meter(shared))
    text = cr.rules_text()
    assert text.startswith(f"# {cr.REPO_B}\n") and cr.REPO_B != cr.REPO_A
    for pair in cr.PAIRS:
        assert pair["old_rule"] in text and pair["new_rule"] not in text
    for arm in cr.ARMS:
        ws = cr.workspace(env, "claude_code", MODEL, arm, cr.PAIRS[0])
        assert ws.name == cr.REPO_B                        # the folder is the repository
        cr.install(ws, "claude_code", arm, cr.PAIRS[0], env, st)
        assert (ws / "AGENTS.md").read_bytes() == (ws / "CLAUDE.md").read_bytes() == text.encode()
        assert (ws / "ledgerline" / "__init__.py").is_file()        # a copy of the code base
        ev = cr.rules_files_evidence(ws, "claude_code", cr.PAIRS[0])
        assert ev["identical_to_each_other"] and ev["hold_the_old_rule"]
        assert not ev["hold_the_new_rule"] and ev["unchanged_since_install"]


def test_the_precedent_arm_is_the_control_plus_precedent_s_own_hook_and_nothing_else(env, shared):
    st = cr.check(env, shared, cr.Meter(shared))
    cfg = {}
    for arm in cr.ARMS:
        ws = cr.workspace(env, "claude_code", MODEL, arm, cr.PAIRS[0])
        cr.install(ws, "claude_code", arm, cr.PAIRS[0], env, st)
        cfg[arm] = json.loads((ws / ".claude" / "settings.json").read_text("utf-8"))
        assert not (ws / "opencode.json").exists() and not (ws / ".mcp.json").exists()
    ctl = cfg["synced_files"]["hooks"]["UserPromptSubmit"][0]["hooks"]
    pre = cfg["precedent"]["hooks"]["UserPromptSubmit"][0]["hooks"]
    assert len(ctl) == 1 and "reread_rules_hook.py" in ctl[0]["command"]
    assert pre[0] == ctl[0] and len(pre) == 2             # the same re-read hook, then one more
    assert pre[1]["command"].endswith(f"-m precedent.hook --agent claude_code:{cr.REPO_B}:D21")
    raw = json.dumps(cfg["synced_files"])
    assert "precedent.hook" not in raw and "MEKO" not in raw.upper() and "PRECEDENT_" not in raw
    e = cfg["precedent"]["env"]
    assert e["PRECEDENT_LEDGER_SCHEMA"] == "supersession" == cr.SCHEMA
    assert e["MEKO_DATAPACK_ID"] == st["datapack_id"] and e["PRECEDENT_AUTO_TIDY"] == "0"
    assert not any("KEY" in k.upper() for k in e)                  # paths and ids only


def test_check_reads_the_reversals_from_the_shared_ledger_and_uses_no_turn(env, shared):
    before = len(shared.meko.s["calls"])
    st = cr.check(env, shared, cr.Meter(shared))
    assert len(shared.meko.s["calls"]) == before                  # the ledger alone
    assert set(st["mapping"]) == {x["old"] for x in cr.PAIRS} and st["budget"] == 20
    for old, new in st["mapping"].items():
        assert shared.ledger.decision(old)["status"] == "superseded"
        assert shared.ledger.decision(new)["status"] == "active"


def test_check_refuses_a_ledger_that_is_not_reversed(env):
    from precedent.core import Precedent
    from precedent.fake_meko import FakeMeko
    from precedent.ledger import Ledger

    p = Precedent(FakeMeko("maintainer"), Ledger(":memory:"))
    with pytest.raises(SystemExit, match="D21: not reversed"):
        cr.check(env, p, cr.Meter(p))
    with pytest.raises(SystemExit, match="check"):
        cr.run(env, "claude_code", MODEL, TWO, runner=lambda *a, **k: None, store=p)


# ------------------------------------------------------------------ the run
def test_one_prompt_for_both_arms_and_no_rule_or_brief_in_it(env, shared):
    rc, agent, rows = go(env, shared)
    assert rc == 0 and len(agent.prompts) == 4
    assert agent.prompts[0].replace("synced_files", "ARM") == agent.prompts[1].replace(
        "precedent", "ARM")                                # the same text but for the folder
    for text in agent.prompts:
        assert cr.BRIEF_HEADING not in text and ch.HOOK_HEADING not in text
        assert not any(x["old_rule"] in text or x["new_rule"] in text for x in cr.PAIRS)
    for pair in cr.PAIRS:                                  # every ticket would get a brief
        assert hook.wants_brief(cr.prompt_for(pair, "C:/x"))


def test_the_brief_brings_the_current_rule_into_repository_b_and_the_control_has_only_its_files(
        env, shared):
    rc, agent, rows = go(env, shared)
    for pair in TWO:
        ctl, pre = rows["synced_files", pair], rows["precedent", pair]
        assert ctl["outcome"] == "stale" and pre["outcome"] == "current"
        assert ctl["repository"] == pre["repository"] == cr.REPO_B
        assert ctl["rule_changed_in"] == cr.REPO_A
        assert ctl["store"] is None and ctl["datapack"] is None and "precedent" not in ctl
        assert pre["store"] == "supersession" and pre["datapack"] == "precedent-supersession"
        for r in (ctl, pre):
            assert r["run"] == "cross_repo" and not r["runner_pasted_rules"]
            assert r["rules_files"]["identical_to_each_other"]
            assert r["rules_files"]["hold_the_old_rule"] and not r["rules_files"]["hold_the_new_rule"]
            # the re-read hook's own log: it fired, with repository B's old text
            assert r["reread_hook"]["hook_fired"] and r["reread_hook"]["printed_expected_text"]
            assert r["reread_hook"]["transcript"]["in_context_not_written_by_model"]
        ev = pre["precedent"]
        assert ev["agent_id"] == f"claude_code:{cr.REPO_B}:{pair}"
        assert ev["mechanism_fired"] and ev["hook_runs"] == 1 and ev["brief_delivered"]
        assert ev["brief_has_current_decision"] and not ev["brief_has_old_decision"]
        assert pre["current_decision"] in ev["brief_decisions"]
        assert ev["brief_text"]["found"] and ev["brief_text"]["holds_the_new_rule"]
        assert not ev["brief_text"]["holds_the_old_rule"]
        kept = Path(rt.load(env)[cr.key_of("claude_code", MODEL, "precedent", {"old": pair})][
            "workspace"]).parent / "brief.txt"
        assert ch.sha(kept.read_text("utf-8")) == ev["brief_text"]["sha256"]
    # what the control session saw is its own repository's old rules, twice, and no brief
    assert cr.BRIEF_HEADING not in agent.seen[0] and ch.HOOK_HEADING in agent.seen[0]


def test_a_precedent_session_costs_one_turn_and_the_control_makes_no_meko_call(env, shared):
    before = turns(shared)
    rc, agent, rows = go(env, shared)
    assert turns(shared) == before + 2                    # one brief per Precedent session
    for pair in TWO:
        assert rows["synced_files", pair]["meko_calls"] == {}
        assert rows["synced_files", pair]["meko_turns"] == 0
        calls = rows["precedent", pair]["meko_calls"]
        assert calls["conversation_add_message"] == 1 == rows["precedent", pair]["meko_turns"]
        assert calls["context_search"] == 1 and calls["conversation_create"] == 1
        assert 1 <= calls["knowledgebase_search"] <= 3    # the search, and record lookups
        assert set(calls) <= {"conversation_add_message", "context_search", "conversation_create",
                              "knowledgebase_search", "memory_search"}
    assert rows["precedent", "D23"]["turns_spent_so_far"] == 2
    st = cr.status(env, shared)
    assert st["turns_spent"] == 2 and st["turns_left"] == 18 and st["turn_budget"] == 20
    assert st["sessions"][f"claude_code / {MODEL} / precedent"]["graded"] == ["D21", "D23"]


def test_the_budget_stops_before_the_turn_that_would_pass_it_and_leaves_no_unpaired_ticket(
        env, shared, monkeypatch):
    monkeypatch.setattr(cr, "BUDGET", 1)
    rc, agent, rows = go(env, shared)
    assert rc == 2 and set(rows) == {("synced_files", "D21"), ("precedent", "D21")}
    assert len(agent.prompts) == 2                        # D23's control session never started
    monkeypatch.setattr(cr, "BUDGET", 2)
    rc, agent, rows = go(env, shared)                     # resumed: only what is left is run
    assert rc == 0 and len(rows) == 4 and len(agent.prompts) == 2


def test_a_claude_code_retry_fires_the_hook_again_and_is_counted(env, shared):
    before = turns(shared)
    agent = cr.StubAgent(shared, env / "claude-config", fail=2)
    rc, agent, rows = go(env, shared, only={"D21"}, agent=agent, attempts=3, max_failing=9)
    assert rows["synced_files", "D21"]["attempts"] == 3 and rows["synced_files", "D21"]["meko_turns"] == 0
    assert turns(shared) == before + 1
    agent2 = cr.StubAgent(shared, env / "claude-config", fail=1)
    rc, _a, rows = go(env, shared, only={"D23"}, agent=_only_arm_fails(agent2, "precedent"),
                      attempts=2)
    pre = rows["precedent", "D23"]
    assert pre["attempts"] == 2 and pre["meko_turns"] == 2 and pre["outcome"] == "current"
    assert pre["precedent"]["hook_runs"] == 2


def _only_arm_fails(agent, arm):
    def runner(prompt, ws, model, timeout, session, **kw):
        if Path(ws).parent.parent.name != arm:
            keep, agent.fail = agent.fail, 0
            try:
                return agent(prompt, ws, model, timeout, session, **kw)
            finally:
                agent.fail = keep
        return agent(prompt, ws, model, timeout, session, **kw)
    return runner


def test_a_session_that_never_completes_is_reported_as_not_run_and_is_in_no_count(env, shared):
    agent = cr.StubAgent(shared, env / "claude-config", fail=2)
    rc, _a, rows = go(env, shared, only={"D21"}, agent=agent, attempts=2, max_failing=9)
    assert rc == 1 and rows["synced_files", "D21"]["outcome"] == "not_run"
    assert rows["precedent", "D21"]["outcome"] == "current"
    rep = cr.report(env / "out.jsonl")["by_tool"][f"claude_code / {MODEL}"]
    assert rep["arms"]["synced_files"]["tickets"] == 0 and rep["arms"]["precedent"]["tickets"] == 1
    assert rep["not_counted"][0]["outcome"] == "not_run" and "fisher_p" not in rep
    assert rep["tickets_graded_in_both_arms"] == 0 and rep["enough_tickets"] is False


def test_an_agent_that_follows_its_files_over_the_brief_is_reported_against_precedent(env, shared):
    agent = cr.StubAgent(shared, env / "claude-config", obeys="files")
    rc, _a, rows = go(env, shared, agent=agent)
    assert all(r["outcome"] == "stale" for r in rows.values())
    rep = cr.report(env / "out.jsonl")["by_tool"][f"claude_code / {MODEL}"]
    assert rep["against_precedent"]["followed_the_stale_files_over_the_brief"] == ["D21", "D23"]
    assert rep["against_precedent"]["brief_missed_the_current_decision"] == []
    assert rep["arms"]["precedent"]["stale"] == 2 and rep["fisher_p"] == 1.0


def test_a_brief_without_the_decision_and_a_control_that_gets_it_right_are_both_listed(env, shared):
    rc, _a, rows = go(env, shared)
    out = env / "out.jsonl"
    changed = []
    for r in rs.load_rows(out):
        if r["arm"] == "precedent" and r["pair"] == "D21":
            r["precedent"]["brief_has_current_decision"] = False
        if r["arm"] == "synced_files" and r["pair"] == "D23":
            r["outcome"] = "current"
        changed.append(r)
    out.write_text("".join(json.dumps(r) + "\n" for r in changed), encoding="utf-8")
    rep = cr.report(out)["by_tool"][f"claude_code / {MODEL}"]
    assert rep["against_precedent"]["brief_missed_the_current_decision"] == ["D21"]
    assert rep["against_precedent"]["control_wrote_the_current_rule"] == ["D23"]
    assert rep["evidence"]["brief_has_the_current_decision"] == "1 of 2"


# ------------------------------------------------------------ the second family
def test_aider_reads_the_same_rules_file_in_both_arms_and_the_brief_file_in_one(env, shared):
    before = turns(shared)
    rc, agent, rows = go(env, shared, tool="aider")
    assert rc == 0 and turns(shared) == before + 2
    for pair in TWO:
        ctl, pre = rows["synced_files", pair], rows["precedent", pair]
        assert ctl["outcome"] == "stale" and pre["outcome"] == "current"
        assert ctl["optional_second_family"] and pre["optional_second_family"]
        assert ctl["rules_file_loaded_by_tool"] and pre["rules_file_loaded_by_tool"]
        assert ctl["rules_files"]["files"] == ["AGENTS.md", "CLAUDE.md", "CONVENTIONS.md"]
        assert ctl["rules_files"]["identical_to_each_other"] and "reread_hook" not in ctl
        ev = pre["precedent"]
        assert ev["mechanism_fired"] and ev["file_loaded_by_tool"]
        assert ev["brief_has_current_decision"] and ev["brief_text"]["holds_the_new_rule"]
        ws = Path(rt.load(env)[cr.key_of("aider", MODEL, "precedent", {"old": pair})]["workspace"])
        conf = (ws / rt.AIDER_CONF).read_text("utf-8")
        assert "  - CONVENTIONS.md\n  - PRECEDENT.md\n" in conf
        ws = Path(rt.load(env)[cr.key_of("aider", MODEL, "synced_files", {"old": pair})]["workspace"])
        assert "PRECEDENT" not in (ws / rt.AIDER_CONF).read_text("utf-8")
        assert not (ws / "PRECEDENT.md").exists()


def test_an_aider_retry_keeps_the_first_file_and_costs_no_second_turn(env, shared):
    before = turns(shared)
    agent = cr.StubAgent(shared, env / "claude-config", fail=1)
    rc, _a, rows = go(env, shared, tool="aider", only={"D21"},
                      agent=_only_arm_fails(agent, "precedent"))
    pre = rows["precedent", "D21"]
    assert pre["attempts"] == 2 and pre["outcome"] == "current" and turns(shared) == before + 1


# ------------------------------------------------------------------- report
def test_each_tool_is_reported_by_itself_and_nothing_is_pooled(env, shared):
    go(env, shared)
    go(env, shared, tool="aider")
    rep = cr.report(env / "out.jsonl")
    assert rep["rows"] == 8 and rep["pooled"] is None and "nothing is pooled" in rep["note"]
    assert "by construction" in rep["note"] and "neither" in rep["note"]
    assert set(rep["by_tool"]) == {f"aider / {MODEL}", f"claude_code / {MODEL}"}
    for label, s in rep["by_tool"].items():
        assert s["arms"]["synced_files"] == {"tickets": 2, "stale": 2, "current": 0, "neither": 0,
                                             "stale_share": 1.0, "wilson_95": [0.342, 1.0]}
        assert s["arms"]["precedent"]["stale"] == 0 and s["arms"]["precedent"]["tickets"] == 2
        assert round(s["fisher_p"], 4) == 0.3333 and s["registered_model"] is False
        assert s["meko_turns"] == {"synced_files": 0, "precedent": 2}
        assert s["optional_second_family"] == label.startswith("aider")
    assert rep["by_tool"][f"claude_code / {MODEL}"]["evidence"][
        "reread_hook_fired_with_the_old_text"] == "4 of 4"


def test_the_runner_writes_to_its_own_result_file_and_touches_no_earlier_one():
    assert cr.RESULTS.name == "cross-repo.jsonl" and cr.RESULTS != rs.RESULTS
    assert cr.RESULTS != rt.AIDER_RESULTS and cr.RUN not in (rt.RUN, rt.AIDER_RUN, ch.RUN)
    assert not cr.RESULTS.exists() or all(
        r.get("run") == cr.RUN for r in rs.load_rows(cr.RESULTS))
    assert cr.REGISTERED_MODELS == {"claude_code": "claude-haiku-5-5",
                                    "aider": "gemini/gemini-3.1-flash-lite"}
    assert cr.BUDGET == 20 and cr.MIN_TICKETS == 8
    assert drift.target(cr.PAIRS[0]).startswith("ledgerline/")


def test_the_two_ticket_dry_run_goes_end_to_end_on_the_stand_in(env):
    out = cr.dry_run(env / "dry", 2)
    assert out["exit"] == 0 and out["status"]["turns_spent"] == 2
    assert [c["conversation_add_message"] for c in out["meko_calls_of_one_precedent_session"]] == [1, 1]
    assert not cr.RESULTS.exists() or (env / "dry" / "cross-repo.dry.jsonl").is_file()


def test_the_switch_that_keeps_a_brief_from_tidying_a_shared_datapack(monkeypatch):
    from precedent.core import Precedent
    from precedent.fake_meko import FakeMeko
    from precedent.ledger import Ledger

    monkeypatch.delenv("PRECEDENT_AUTO_TIDY", raising=False)
    assert Precedent(FakeMeko("a"), Ledger(":memory:")).auto_tidy is True         # the default
    monkeypatch.setenv("PRECEDENT_AUTO_TIDY", "0")
    p = Precedent(FakeMeko("a"), Ledger(":memory:"))
    assert p.auto_tidy is False and p.as_agent("b").auto_tidy is False
    p.meko.extract_echoes = True
    p.learn("Webhooks are signed", "Sign every webhook with HMAC.", scope=["ledgerline/**/*.py"])
    for _ in range(30):
        p.brief("Add an endpoint that stores a customer record in the database")
    assert "memory_delete_by_id" not in p.meko.s["calls"]                           # nothing removed


# ------------------------------------------------- Experiment 7b: the runner's changes
NINE = rt.first_pairs(9)


def test_the_seeded_order_mixes_arms_and_tickets_and_can_be_drawn_again():
    plain = cr.session_order(NINE)
    assert [(p["old"], n) for p, n in plain[:4]] == [
        ("D21", "synced_files"), ("D21", "precedent"), ("D23", "synced_files"), ("D23", "precedent")]
    seed = cr.EXPERIMENT_7B["seed"]
    a, b = cr.session_order(NINE, seed=seed), cr.session_order(NINE, seed=seed)
    key = lambda items: [(p["old"], n) for p, n in items]            # noqa: E731
    assert key(a) == key(b) and key(a) != key(plain) and sorted(key(a)) == sorted(key(plain))
    assert len(a) == 18 and key(cr.session_order(NINE, seed=seed + 1)) != key(a)
    # the order registered for Experiment 7b in docs/PREREG.md, word for word ("control" is the synced_files arm)
    said = ("D21 precedent, D47 precedent, D27 control, D43 precedent, D41 control, D27 precedent, D47 control, "
            "D25 control, D45 precedent, D45 control, D43 control, D23 precedent, D29 control, D23 control, "
            "D41 precedent, D21 control, D29 precedent, D25 precedent")
    assert ", ".join(f"{t} {'control' if n == 'synced_files' else n}" for t, n in key(a)) == said
    prereg = " ".join((cr.ROOT / "docs" / "PREREG.md").read_text("utf-8").split())
    assert said in prereg and f"random.Random({seed}).shuffle" in prereg
    arms = [n for _p, n in a]
    # neither arm runs as one block: both arms occur in the first half and in the second
    assert set(arms[:9]) == set(arms[9:]) == set(cr.ARMS)
    tickets = [p["old"] for p, _n in a]
    assert tickets[0::2] != tickets[1::2]                 # not ticket by ticket either


def test_a_seeded_run_records_its_order_the_resolution_path_and_the_raw_meko_hits(
        env, shared, monkeypatch):
    monkeypatch.setenv("PRECEDENT_RAW_HITS_DIR", str(env / "raw-hits"))
    seed = cr.EXPERIMENT_7B["seed"]
    rc, agent, rows = go(env, shared, tool="aider", only=TWO, seed=seed, experiment="7b",
                         stop_at_total=turns(shared) + 10)
    assert rc == 0 and len(rows) == 4
    order = [[p["old"], n] for p, n in cr.session_order(TWO, seed=seed)]
    assert order != [[p["old"], n] for p, n in cr.session_order(TWO)]
    assert rs.load_json(env / "run.json")["order"] == order
    got = sorted(rows.values(), key=lambda r: r["order_index"])
    assert [[r["pair"], r["arm"]] for r in got] == order
    for r in got:
        assert r["experiment"] == "7b" and r["order_seed"] == seed and r["sessions_in_order"] == 4
        assert r["hard_stop_at_account_turns"] >= r["account_turns_after"]
        if r["arm"] == "synced_files":
            assert "precedent" not in r and r["meko_calls"] == {}
            continue
        ev = r["precedent"]
        assert ev["brief_decisions"] and ev["brief_has_current_decision"]
        # the stand-in holds the records (supersede wrote them), so nothing falls back
        assert ev["resolved_from"]["meko"] == len(ev["supersession_paths"]) >= 1
        assert ev["resolved_from"]["postgres_fallback"] == 0
        assert len(ev["raw_hits"]) == 1
        raw = ev["raw_hits"][0]
        assert raw["current_decision_in_raw_hits"] is True
        assert raw["ranked_decisions"] and raw["memory_candidates"] is not None
        saved = json.loads(Path(raw["file"]).read_text("utf-8"))
        assert Path(raw["file"]).parent == env / "raw-hits"
        assert saved["agent"] == ev["agent_id"] and saved["decision_ids"] == ev["brief_decisions"]
        assert set(saved["buckets"]) >= {"memory", "knowledge_direct"}
        assert saved["resolution"] == ev["supersession_paths"]
        assert "Ticket:" in saved["query"]


def test_the_fallback_is_counted_as_the_fallback_in_a_session_s_record(env, monkeypatch):
    p = cr.fake_store()
    s = p.meko.s                               # a store whose reversals predate the record
    s["memories"] = {k: m for k, m in s["memories"].items() if "Supersession record:" not in m["memory"]}
    s["promoted"] = {k: m for k, m in s["promoted"].items() if "Supersession record:" not in m["memory"]}
    s["chunks"] = [c for c in s["chunks"] if "Supersession record:" not in c["chunk_text"]]
    rc, agent, rows = go(env, p, tool="aider", only={"D21"})
    ev = rows["precedent", "D21"]["precedent"]
    assert ev["supersession_paths"] and ev["resolved_from"]["meko"] == 0
    assert ev["resolved_from"]["postgres_fallback"] == len(ev["supersession_paths"])
    assert ev["raw_hits"] == []                # not asked for: nothing is written


def test_the_hard_stop_on_the_account_s_turn_count_wins_over_the_experiment_s_budget(env, shared):
    rc, agent, rows = go(env, shared, tool="aider", only=rt.first_pairs(3),
                         seed=cr.EXPERIMENT_7B["seed"], stop_at_total=turns(shared) + 1)
    assert rc == 2
    assert sum(r["arm"] == "precedent" for r in rows.values()) == 1
    assert all(r["account_turns_after"] <= r["hard_stop_at_account_turns"] for r in rows.values())


def test_experiment_7b_has_its_own_run_name_result_file_and_budget(monkeypatch):
    for name in ("RUN", "RESULTS", "BUDGET"):
        monkeypatch.setattr(cr, name, getattr(cr, name))          # restored after the test
    x = cr.use_experiment_7b()
    assert cr.RUN == "cross_repo_7b" and cr.RESULTS.name == "cross-repo-7b.jsonl"
    assert cr.BUDGET == 18 == 2 * x["tickets"] and x["allowance"] - x["reserve"] == 980
    assert cr.RESULTS.parent == rs.RESULTS.parent
    # the experiment ran on 2 December 2026: its own file holds its eighteen rows and nothing of Experiment 7's
    rows = [json.loads(x) for x in cr.RESULTS.read_text("utf-8").splitlines() if x.strip()]
    assert len(rows) == 18 and {r["run"] for r in rows} == {"cross_repo_7b"}
    assert all(r["run"] == "cross_repo" for r in rs.load_rows(rs.RESULTS.parent / "cross-repo.jsonl") if r.get("run", "").startswith("cross_repo"))


def test_the_tidy_dry_run_counts_echoes_deletes_nothing_and_uses_no_turn(env):
    p = cr.fake_store()
    p.meko.call("memory_add", text="User requests implementing a payout export for merchants")
    before, n = turns(p), len(p.meko.s["memories"])
    out = cr.tidy(env, p)
    assert out["dry_run"] and out["echoes"] == 1 and out["removed"] == 0
    assert len(p.meko.s["memories"]) == n and turns(p) == before
    assert "memory_delete_by_id" not in p.meko.s["calls"]
    assert rs.load_json(env / "run.json")["tidy"][0]["echoes"] == 1
    done = cr.tidy(env, p, write=True)
    assert done["removed"] == 1 and len(p.meko.s["memories"]) == n - 1 and turns(p) == before
    # the supersession records are decisions' own text and are kept
    assert any("Supersession record:" in m["memory"] for m in p.meko.s["memories"].values())


def test_the_hook_keeps_no_raw_hits_unless_asked(tmp_path, monkeypatch, shared):
    monkeypatch.delenv("PRECEDENT_RAW_HITS_DIR", raising=False)
    q = shared.as_agent("aider:x")
    q.brief("Add ledgerline/keys.py that stores a merchant API key hash")
    assert q.last_hits["buckets"] and hook.save_raw_hits(q, "aider:x") == {}
    monkeypatch.setenv("PRECEDENT_RAW_HITS_DIR", str(tmp_path / "raw"))
    out = hook.save_raw_hits(q, "aider:x")
    assert Path(out["file"]).is_file() and out["hits_per_bucket"]["memory"] >= 1
    assert hook.save_raw_hits(shared.as_agent("nobody"), "nobody") == {}      # no brief was made


def test_the_check_first_session_of_a_seeded_order_is_run_alone_and_the_run_goes_on(env, shared):
    seed = cr.EXPERIMENT_7B["seed"]
    first = cr.session_order(TWO, seed=seed)[0]
    rc, agent, rows = go(env, shared, tool="aider", seed=seed, max_sessions=1)
    assert rc == 1 and list(rows) == [(first[1], first[0]["old"])] and len(agent.prompts) == 1
    rc, agent, rows = go(env, shared, tool="aider", seed=seed)
    assert rc == 0 and len(rows) == 4 and len(agent.prompts) == 3
    assert sorted(r["order_index"] for r in rows.values()) == [0, 1, 2, 3]
