"""Experiment 8 (demo/cross_repo.py --experiment 8; docs/PREREG_ADDENDUM_2026-12-06.md).

Everything here runs on the in-process stand-in for Meko and a stub agent that does what the
tool does with the files the runner installs. No Meko call, no model call, no real tool.
"""
import contextlib
import io
import json
import os
import types
from pathlib import Path

import pytest

from demo import cross_repo as cr
from demo import recall_story as rs
from demo import recall_tool as rt
from tests.test_cross_repo import MODEL, TWO, env, shared, turns  # noqa: F401  (fixtures)

NINE = rt.first_pairs(9)
SEED = 20261206
# the order registered for Experiment 8 in docs/PREREG_ADDENDUM_2026-12-06.md, word for word
# ("control" is the synced_files arm); the same in both blocks
ORDER_8 = ("D21 precedent, D41 precedent, D45 control, D47 precedent, D43 precedent, "
           "D45 precedent, D29 precedent, D25 control, D27 precedent, D21 control, "
           "D23 precedent, D27 control, D25 precedent, D43 control, D47 control, D41 control, "
           "D29 control, D23 control")
ADDENDUM = cr.ROOT / "docs" / "PREREG_ADDENDUM_2026-12-06.md"


@pytest.fixture()
def x8(monkeypatch):
    """Experiment 8's settings, restored after the test."""
    for name in ("RUN", "RESULTS", "BUDGET", "AGENT_MARK", "REGISTERED_MODELS"):
        monkeypatch.setattr(cr, name, getattr(cr, name))
    monkeypatch.setenv("PRECEDENT_BRIEF_TURN", "0")
    monkeypatch.setenv("PRECEDENT_AUTO_TIDY", "0")
    for k in ("PRECEDENT_RAW_HITS_DIR", "OPENCODE_BIN"):
        monkeypatch.delenv(k, raising=False)
    return cr.use_experiment_8()


def go8(root, p, tool="opencode", only=TWO, agent=None, results=None, limits=None, **kw):
    cr.check(root, p, cr.Meter(p))
    agent = agent or cr.StubAgent(p)
    out = results or root / "out8.jsonl"
    rc = cr.run(root, tool, MODEL, only, runner=agent, store=p, sleep=lambda s: None,
                refresher=rt.in_process_refresher(p), results=out, seed=SEED, experiment="8",
                limits=limits or cr.EXPERIMENT_8,
                extra_row={"block": "test", "optional_second_family": False}, **kw)
    return rc, agent, {(r["arm"], r["pair"]): r for r in rs.load_rows(out)}


def _said(items) -> str:
    return ", ".join(f"{p['old']} {'control' if n == 'synced_files' else n}" for p, n in items)


# ------------------------------------------------------------------- order
def test_the_order_of_experiment_8_is_fixed_by_its_seed_and_registered():
    a = cr.session_order(NINE, seed=SEED)
    assert cr.EXPERIMENT_8["seed"] == SEED and len(a) == 18
    assert _said(a) == ORDER_8 and _said(cr.session_order(NINE, seed=SEED)) == ORDER_8
    assert _said(a) != _said(cr.session_order(NINE, seed=cr.EXPERIMENT_7B["seed"]))
    text = " ".join(ADDENDUM.read_text("utf-8").split())
    assert ORDER_8 in text and f"random.Random({SEED}).shuffle" in text
    arms = [n for _p, n in a]
    assert set(arms[:9]) == set(arms[9:]) == set(cr.ARMS)


def test_order_prints_it_without_any_meko_call(x8, tmp_path, monkeypatch):
    monkeypatch.setattr(cr.stale, "build", lambda *a, **k: pytest.fail("no store"))
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        assert cr.main(["order", str(tmp_path), "--experiment", "8"]) == 0
    got = json.loads(buf.getvalue())
    assert got["seed"] == SEED
    assert ", ".join(f"{t} {'control' if n == 'synced_files' else n}"
                     for t, n in got["order"]) == ORDER_8


# --------------------------------------------------------------- settings
def test_experiment_8_has_its_own_run_name_result_files_ids_and_no_turn_budget(x8):
    assert cr.RUN == "cross_repo_8" and cr.BUDGET == 0
    assert cr.results_8("opencode").name == "cross-repo-8-opencode.jsonl"
    assert cr.results_8("aider").name == "cross-repo-8-aider.jsonl"
    assert cr.results_8("aider").parent == rs.RESULTS.parent
    assert cr.agent_id("opencode", {"old": "D21"}) == "opencode:ledgerline-payouts:D21:x8"
    assert cr.agent_id("aider", {"old": "D21"}) == "aider:ledgerline-payouts:D21:x8"
    assert cr.block_8("opencode", "opencode/deepseek-v4.1-flash-free") == ("8A", 0)
    assert cr.block_8("aider", "gemini/gemini-3.5-flash") == ("8B", 0)
    assert cr.block_8("opencode", "opencode/big-pickle") == ("8B", 2)
    assert cr.block_8("aider", "gemini/gemini-3.1-flash-lite") is None
    # rows of Experiments 7 and 7b are untouched: their files hold only their own runs
    for name, run in (("cross-repo.jsonl", "cross_repo"), ("cross-repo-7b.jsonl", "cross_repo_7b")):
        rows = rs.load_rows(rs.RESULTS.parent / name)
        assert rows and {r["run"] for r in rows} == {run}


def test_without_the_mark_the_ids_of_experiment_7_are_unchanged():
    assert cr.AGENT_MARK == ""
    assert cr.agent_id("aider", {"old": "D21"}) == "aider:ledgerline-payouts:D21"


# ----------------------------------------------------------- opencode path
def test_opencode_gets_the_same_old_rules_in_both_arms_and_the_brief_file_in_one(env, shared, x8):
    before = turns(shared)
    rc, agent, rows = go8(env, shared)
    assert rc == 0 and len(rows) == 4
    assert turns(shared) == before                    # no brief saved a conversation turn
    for pair in TWO:
        ctl, pre = rows["synced_files", pair], rows["precedent", pair]
        assert ctl["outcome"] == "stale" and pre["outcome"] == "current"
        for r in (ctl, pre):
            assert r["run"] == "cross_repo_8" and r["experiment"] == "8" and r["order_seed"] == SEED
            assert r["rules_files"]["files"] == ["AGENTS.md", "RULES.md", "CONVENTIONS.md"]
            assert r["rules_files"]["identical_to_each_other"]
            assert r["rules_files"]["hold_the_old_rule"] and not r["rules_files"]["hold_the_new_rule"]
            assert r["rules_file_loaded_by_tool"] and "reread_hook" not in r
            assert r["opencode_config"]["rules_files_above_the_workspace"] == []
            assert "not asked" in r["opencode_config"]["source"]
            assert r["meko_turns"] == 0 and r["brief_turn_saved"] is False
            assert r["block"] == "test" and r["optional_second_family"] is False
            assert r["hard_stops"] == {"turn_stop": 980, "kb_stop": 950, "context_stop": 950,
                                       "memory_stop": 9500}
            assert r["runner_pasted_rules"] is False and r["runner_pasted_brief"] is False
        assert ctl["meko_calls"] == {} and "precedent" not in ctl
        assert ctl["opencode_config"]["instructions"] == []
        assert pre["opencode_config"]["instructions"] == ["PRECEDENT.md"]
        assert pre["meko_calls"].get("context_search") == 1
        assert pre["meko_calls"].get("knowledgebase_search", 0) >= 1
        assert "conversation_add_message" not in pre["meko_calls"]
        ev = pre["precedent"]
        assert ev["agent_id"] == f"opencode:ledgerline-payouts:{pair}:x8"
        assert ev["mechanism_fired"] and ev["file_loaded_by_tool"]
        assert ev["brief_has_current_decision"] and ev["brief_text"]["holds_the_new_rule"]
        ws = Path(rt.load(env)[cr.key_of("opencode", MODEL, "synced_files", {"old": pair})]["workspace"])
        assert not (ws / "PRECEDENT.md").exists() and not (ws / rt.AIDER_CONF).exists()
        assert json.loads((ws / "opencode.json").read_text("utf-8"))["instructions"] == []
    # the prompt is the same in both arms and holds no rule and no brief
    # (the workspace path differs by arm; the rest of the text is the same for a ticket)
    bodies = [p.split("\n", 1)[1] for p in agent.prompts]
    assert len(set(bodies)) == 2 and all(bodies.count(b) == 2 for b in bodies)
    for p in agent.prompts:
        assert "## Team precedent" not in p and "PRECEDENT" not in p
    # each session saw AGENTS.md; only the precedent arm also saw the brief
    loaded = [s for s in agent.seen if "## Team precedent" in s]
    assert len(loaded) == 2 and len(agent.seen) == 4


def test_a_seeded_opencode_run_records_its_order_and_the_raw_meko_hits(env, shared, x8, monkeypatch):
    monkeypatch.setenv("PRECEDENT_RAW_HITS_DIR", str(env / "raw-hits"))
    rc, agent, rows = go8(env, shared)
    order = [[p["old"], n] for p, n in cr.session_order(TWO, seed=SEED)]
    assert rs.load_json(env / "run.json")["order"] == order
    got = sorted(rows.values(), key=lambda r: r["order_index"])
    assert [[r["pair"], r["arm"]] for r in got] == order
    for r in got:
        if r["arm"] != "precedent":
            continue
        ev = r["precedent"]
        assert len(ev["raw_hits"]) == 1 and ev["raw_hits"][0]["current_decision_in_raw_hits"]
        assert Path(ev["raw_hits"][0]["file"]).parent == env / "raw-hits"
        assert ev["resolved_from"]["meko"] >= 1 and ev["resolved_from"]["postgres_fallback"] == 0


def test_an_opencode_retry_keeps_the_first_file_and_makes_no_second_brief(env, shared, x8):
    agent = cr.StubAgent(shared, fail=1)
    calls = len(shared.meko.s["calls"])

    def only_precedent_fails(prompt, ws, *a, **k):
        if Path(ws).parent.parent.name == "precedent" or agent.fail == 0:
            return agent(prompt, ws, *a, **k)
        agent.fail, out = 0, agent(prompt, ws, *a, **k)
        agent.fail = 1
        return out
    rc, _a, rows = go8(env, shared, only={"D21"}, agent=only_precedent_fails)
    pre = rows["precedent", "D21"]
    assert pre["attempts"] == 2 and pre["outcome"] == "current"
    assert shared.meko.s["calls"][calls:].count("context_search") == 1


def test_aider_under_experiment_8_uses_its_own_ids_and_saves_no_turn(env, shared, x8):
    before = turns(shared)
    rc, agent, rows = go8(env, shared, tool="aider")
    assert rc == 0 and turns(shared) == before
    pre = rows["precedent", "D21"]
    assert pre["precedent"]["agent_id"] == "aider:ledgerline-payouts:D21:x8"
    assert pre["precedent"]["file_loaded_by_tool"] and pre["rules_file_loaded_by_tool"]
    assert pre["outcome"] == "current" and rows["synced_files", "D21"]["outcome"] == "stale"


# ------------------------------------------------------------- the stops
def _meter(calls: list[str]) -> cr.Meter:
    return cr.Meter(types.SimpleNamespace(meko=types.SimpleNamespace(s={"calls": calls})))


def test_the_hard_stops_on_the_account_s_counts():
    lim, st = cr.EXPERIMENT_8, {"usage_calls_at_start": 0}
    ok = lambda calls: cr.brief_refused(st, _meter(calls), dict(lim, briefs=10**6))  # noqa: E731
    assert ok(["conversation_add_message"] * 980) == ""
    assert "conversation turns" in ok(["conversation_add_message"] * 981)
    assert ok(["knowledgebase_search"] * 949) == ""
    assert "kb_searches" in ok(["knowledgebase_search"] * 950)
    assert ok(["context_search"] * 949) == ""
    assert "context_searches" in ok(["context_search"] * 949 + ["selflearning_verify"])
    # the experiment's own budget counts briefs (context searches) from `check` on
    st2 = {"usage_calls_at_start": 5}
    assert cr.brief_refused(st2, _meter(["context_search"] * 5 + ["context_search"] * 35), lim) == ""
    assert "36 briefs" in cr.brief_refused(st2, _meter(["context_search"] * 5 + ["context_search"] * 36), lim)


def test_the_memory_adds_stop():
    lim, st = dict(cr.EXPERIMENT_8, briefs=10**6), {"usage_calls_at_start": 0}
    assert lim["memory_stop"] == 9500
    # an Experiment 8 brief makes no memory add: refused only once the count is past 9,500
    assert cr.brief_refused(st, _meter(["memory_add"] * 9500), lim) == ""
    assert "memory adds" in cr.brief_refused(st, _meter(["memory_add"] * 9501), lim)
    # a step that would make adds is refused if they would take the count past the stop
    assert cr.memory_refused(_meter(["memory_add"] * 9498), lim, 2) == ""
    assert "9500" in cr.memory_refused(_meter(["memory_add"] * 9499), lim, 2)
    assert cr.brief_refused(st, _meter(["memory_add"] * 9499), lim, memory_adds=2) != ""


def test_a_run_past_the_memory_adds_stop_starts_no_brief(env, shared, x8):
    lim = dict(cr.EXPERIMENT_8, memory_stop=0)
    rc, agent, rows = go8(env, shared, only=rt.first_pairs(2), limits=lim)
    assert rc == 2
    assert not [r for r in rows.values() if r["arm"] == "precedent"]


def test_the_brief_budget_stops_before_a_brief_and_leaves_no_unpaired_control(env, shared, x8):
    rc, agent, rows = go8(env, shared, only=rt.first_pairs(3), limits=dict(cr.EXPERIMENT_8, briefs=1))
    assert rc == 2
    pre = [r for r in rows.values() if r["arm"] == "precedent"]
    assert len(pre) == 1
    paired = {r["pair"] for r in pre}
    assert all(r["pair"] in paired for r in rows.values())


def test_the_runner_refuses_experiment_8_without_its_switches(env, shared, x8, monkeypatch):
    cr.check(env, shared, cr.Meter(shared))
    for k in ("PRECEDENT_BRIEF_TURN", "PRECEDENT_AUTO_TIDY"):
        monkeypatch.setenv(k, "1")
        with pytest.raises(SystemExit, match="PRECEDENT_BRIEF_TURN=0"):
            cr.run(env, "opencode", MODEL, TWO, runner=lambda *a, **k: None, store=shared,
                   limits=cr.EXPERIMENT_8)
        monkeypatch.setenv(k, "0")


def test_a_brief_that_saves_a_turn_anyway_stops_the_run(env, shared, x8):
    inner = rt.in_process_refresher(shared)

    def leaky(*a, **k):                     # as if the switch did not reach the command
        os.environ["PRECEDENT_BRIEF_TURN"] = "1"
        try:
            return inner(*a, **k)
        finally:
            os.environ["PRECEDENT_BRIEF_TURN"] = "0"
    cr.check(env, shared, cr.Meter(shared))
    out = env / "out8.jsonl"
    rc = cr.run(env, "opencode", MODEL, rt.first_pairs(3), runner=cr.StubAgent(shared),
                store=shared, sleep=lambda s: None, refresher=leaky, results=out, seed=SEED,
                experiment="8", limits=cr.EXPERIMENT_8)
    rows = rs.load_rows(out)
    assert rc == 5 and rows[-1]["arm"] == "precedent" and rows[-1]["brief_turn_saved"] is True
    assert sum(r["arm"] == "precedent" for r in rows) == 1


# ----------------------------------------------------------- the command line
def test_the_command_line_runs_only_registered_models_and_opencode_only_in_experiment_8(
        x8, tmp_path, monkeypatch):
    monkeypatch.setattr(cr.stale, "build", lambda *a, **k: pytest.fail("no store"))
    with pytest.raises(SystemExit):
        cr.main(["run", str(tmp_path), "--experiment", "8", "--tool", "opencode",
                 "--model", "opencode/some-other-model"])
    with pytest.raises(SystemExit):
        cr.main(["run", str(tmp_path), "--experiment", "8", "--tool", "aider",
                 "--model", "gemini/gemini-3.1-flash-lite"])
    with pytest.raises(SystemExit):
        cr.main(["run", str(tmp_path), "--experiment", "8", "--tool", "opencode",
                 "--model", "opencode/deepseek-v4.1-flash-free", "--arm", "precedent"])
    for k in ("RUN", "RESULTS", "BUDGET", "AGENT_MARK"):
        monkeypatch.setattr(cr, k, {"RUN": "cross_repo", "BUDGET": 20, "AGENT_MARK": ""}.get(
            k, getattr(cr, k)))
    with pytest.raises(SystemExit):
        cr.main(["run", str(tmp_path), "--tool", "opencode", "--model", "opencode/big-pickle"])


def test_opencode_config_sees_a_rules_file_above_the_workspace(tmp_path):
    ws = tmp_path / "a" / "ws"
    ws.mkdir(parents=True)
    (ws / "AGENTS.md").write_text("x", encoding="utf-8")
    (ws / "opencode.json").write_text(json.dumps({"instructions": ["PRECEDENT.md"]}), encoding="utf-8")
    got = cr.opencode_config(ws, ask_tool=False)
    assert got["loads_rules_file"] and not got["loads_precedent_file"]
    (ws / "PRECEDENT.md").write_text("y", encoding="utf-8")
    (tmp_path / "AGENTS.md").write_text("z", encoding="utf-8")
    got = cr.opencode_config(ws, ask_tool=False)
    assert not got["loads_rules_file"] and got["loads_precedent_file"]
    assert got["rules_files_above_the_workspace"] == [str(tmp_path / "AGENTS.md")]


# ------------------------------------------------------------------- report
def test_each_block_is_reported_by_itself_and_the_pooled_secondary_is_added(env, shared, x8):
    fa, fb = env / "a.jsonl", env / "b.jsonl"
    go8(env, shared, tool="opencode", results=fa)
    go8(env, shared, tool="aider", results=fb)
    rep = cr.report_8([fa, fb])
    assert set(rep["blocks"]) == {f"opencode / {MODEL}", f"aider / {MODEL}"}
    for s in rep["blocks"].values():
        assert s["arms"]["synced_files"]["stale"] == 2 and s["arms"]["precedent"]["stale"] == 0
        assert s["block"] == "test" and "fisher_p" in s
    pooled = rep["secondary_pooled"]
    assert pooled["synced_files"] == "4 of 4" and pooled["precedent"] == "0 of 4"
    assert pooled["fisher_p"] == pytest.approx(1 / 35, rel=1e-6)
    assert pooled["mantel_haenszel_odds_ratio"] == float("inf")
    assert "0.0034" in rep["quote_with"] and "0.57" in rep["quote_with"]


def test_mantel_haenszel_odds_ratio():
    assert cr.mantel_haenszel_or([(8, 1, 1, 8), (8, 1, 1, 8)]) == pytest.approx(64.0)
    assert cr.mantel_haenszel_or([(0, 9, 0, 9)]) is None


def test_the_experiment_8_dry_run_goes_end_to_end_on_the_stand_in(env, x8, monkeypatch):
    out = cr.dry_run(env, 2, "opencode", experiment8=True)
    assert out["exit"] == 0
    assert all("conversation_add_message" not in c for c in out["meko_calls_of_one_precedent_session"])
    s = out["report"]["by_tool"]["opencode / stub/model"]
    assert s["arms"]["precedent"]["stale"] == 0 and s["arms"]["synced_files"]["stale"] == 2


def test_result_rows_carry_the_datapack_name_never_its_id(env, shared, x8, monkeypatch):
    monkeypatch.setenv("PRECEDENT_RAW_HITS_DIR", str(env / "raw-hits"))
    rc, agent, rows = go8(env, shared)
    dp = rs.load_json(env / "run.json")["datapack_id"]
    assert rc == 0 and dp
    text = (env / "out8.jsonl").read_text("utf-8")
    assert dp not in text and "precedent-supersession" in text
    row = {"a": f"https://x/datapacks/{dp}/m", "b": [dp]}
    assert cr.redact_datapack(row, dp) == {"a": f"https://x/datapacks/{cr.REDACTED}/m",
                                           "b": [cr.REDACTED]}
    assert cr.redact_datapack(row, None) is row
