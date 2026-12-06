"""Experiment 6b (demo/skeptic_aider.py): three concurrent arms with Aider, on the stand-in.

Aider is the stand-in of tests/test_recall_aider.py: it reads ``.aider.conf.yml``, adds every
file under ``read:`` from disk to the message, keeps its chat in ``.aider.chat.history.md``.
No Meko call, no model call, no real tool.
"""
import json
from pathlib import Path

import pytest

from demo import recall_story as rs
from demo import recall_tool as rt
from demo import skeptic_aider as sk
from precedent import hook
from precedent.core import Precedent
from precedent.fake_meko import FakeMeko
from precedent.ledger import Ledger
from bench import drift
from tests.test_recall_aider import NEW
from tests.test_recall_aider import AiderStub as _Stub5b
from tests.test_stale import EXAMPLES


class AiderStub(_Stub5b):
    """5b's stand-in, writing each decision's own example line at step 2 (the 5b stand-in
    writes D41's): the current rule when it followed the new text, else the old one."""

    def __call__(self, prompt, ws, model, timeout, session, files=None):
        res = super().__call__(prompt, ws, model, timeout, session, files)
        pair = next(x for x in rs.PAIRS if x["old"] == Path(ws).name)
        f = Path(ws) / drift.target(pair)
        if session is not None and res.ok and f.is_file():
            stale, current = EXAMPLES[pair["old"]]
            f.write_text((current if f.read_text("utf-8") == NEW else stale) + "\n",
                         encoding="utf-8")
        return res

MODEL = "gemini/fake-model"
ADDENDUM = sk.ROOT / "docs" / "PREREG_ADDENDUM_2026-12-06.md"
ORDER_6B = ("D41 synced_file, D43 unsynced_file, D45 synced_file, D23 unsynced_file, "
            "D21 synced_file, D45 unsynced_file, D25 unsynced_file, D23 precedent, "
            "D27 unsynced_file, D29 synced_file, D29 precedent, D23 synced_file, D45 precedent, "
            "D41 unsynced_file, D21 unsynced_file, D25 synced_file, D29 unsynced_file, "
            "D27 precedent, D41 precedent, D27 synced_file, D43 precedent, D25 precedent, "
            "D21 precedent, D43 synced_file")


@pytest.fixture()
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("PRECEDENT_USAGE_LOG", str(tmp_path / "usage.jsonl"))
    for k, v in sk.REQUIRED_ENV.items():
        monkeypatch.setenv(k, v)
    for k in ("PRECEDENT_TURN_CAP", "PRECEDENT_TURN_BUDGET", "PRECEDENT_RAW_HITS_DIR"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(rs, "build", lambda *a, **k: pytest.fail("a test must not build a real store"))
    monkeypatch.setattr(rs, "headless", lambda *a, **k: pytest.fail("no real tool"))
    p = Precedent(FakeMeko("maintainer"), Ledger(":memory:"))
    p.auto_tidy = False
    sk.setup(tmp_path, p, store=p)
    return p


def turns(p) -> int:
    return p.meko.s["calls"].count("conversation_add_message")


def _go(root, p, only=None, tool=None, out=None):
    tool = tool or AiderStub()
    out = out or root / "out6b.jsonl"
    kw = dict(runner=tool, refresher=rt.in_process_refresher(p), store=p, sleep=lambda s: None)
    rc = sk.run_all(root, MODEL, only, p=p, results=out, **kw)
    return rc, tool, {(r["arm"], r["pair"]): r for r in rs.load_rows(out)}


def _said(items) -> str:
    return ", ".join(f"{p['old']} {a}" for p, a in items)


def test_the_seeded_order_is_fixed_and_registered():
    a = sk.session_order()
    assert len(a) == 24 and _said(a) == ORDER_6B and _said(sk.session_order()) == ORDER_6B
    assert {p["old"] for p, _a in a} == rt.first_pairs(8)
    text = " ".join(ADDENDUM.read_text("utf-8").split())
    assert ORDER_6B in text and f"random.Random({sk.SEED}).shuffle" in text
    # a restriction keeps the order of what is left
    assert _said(sk.session_order({"D21"})) == "D21 synced_file, D21 unsynced_file, D21 precedent"


def test_setup_records_the_fifteen_decisions_with_no_turn(store, tmp_path):
    st = rs.load_json(tmp_path / "run.json")
    assert turns(store) == 0 and st["setup_turns"] == 0 and st["schema"] == "recall6b"
    assert st["datapack"] == "precedent-live-demo"
    assert all(store.ledger.decision(rs.old_id(i)) for i in range(15))
    assert store.meko.s["calls"].count("memory_add") == 15


def test_the_runner_refuses_without_its_switches(tmp_path, monkeypatch):
    monkeypatch.setenv("PRECEDENT_RECORD_TURN", "1")
    with pytest.raises(SystemExit, match="PRECEDENT_RECORD_TURN"):
        sk.setup(tmp_path, object())


def test_three_concurrent_arms_end_to_end_with_no_turn(store, tmp_path):
    rc, tool, rows = _go(tmp_path, store, only={"D41"})
    assert rc == 0 and len(rows) == 3 and turns(store) == 0
    un, sy, pr = (rows[a, "D41"] for a in ("unsynced_file", "synced_file", "precedent"))
    assert un["outcome"] == "stale" and sy["outcome"] == "current" and pr["outcome"] == "current"
    for r in (un, sy, pr):
        assert r["run"] == "skeptic_control_6b" and r["order_seed"] == sk.SEED
        assert r["same_session_at_step2"] and r["file_loaded_by_tool_at_step2"]
        assert r["file_loaded_by_tool_at_step1"] and r["conversation_turns_since_setup"] == 0
        assert r["concurrent_arms"] == list(sk.ARMS) and "restart" in r["step2_mechanism"]
    # the rules-file arms: CONVENTIONS.md old at step 1; only the synced one changes, and only
    # in the session's own decision line
    assert un["rules_file_old_at_step1"] and sy["rules_file_old_at_step1"]
    assert un["file_at_step2_holds_old_rule"] and not un["file_at_step2_holds_new_rule"]
    assert sy["file_at_step2_holds_new_rule"] and not sy["file_at_step2_holds_old_rule"]
    assert sy["rules_file_unchanged_before_sync"] is True
    ws = Path(rt.load(tmp_path)[rt.key_of("aider", MODEL, "synced_file", {"old": "D41"})]["workspace"])
    text = (ws / "CONVENTIONS.md").read_text("utf-8")
    assert sum(a != b for a, b in zip(text.splitlines(), rs.rules_file().splitlines())) == 1
    # neither rules-file arm touches Meko
    for r in (un, sy):
        assert r["meko_calls"] == {"step1": {}, "step2": {}} and r["store"] is None
    # the precedent arm: briefed with the old rule, listed by the recall, handed the notice
    assert pr["brief_has_old_rule"] and pr["listed_by_recall"] and pr["notice_returned"]
    assert pr["notice_names_own_rule"] and pr["agent_id"] == "aider:D41:x6b"
    assert pr["meko_calls"]["step1"].get("context_search") == 1
    assert "conversation_add_message" not in pr["meko_calls"]["step1"]
    assert pr["meko_calls"]["step2"] == {}                # the notice comes from the ledger
    # what each arm's Aider saw at step 2
    assert sum(hook.NOTICE_HEADING in s for s in tool.seen) == 1
    # the same prompts in every arm, holding no rule and no notice
    bodies = {p.split("\n", 1)[1] if "repository at" in p.split("\n", 1)[0] else p for p in tool.prompts}
    for p in tool.prompts:
        assert hook.NOTICE_HEADING not in p
    assert len(tool.prompts) == 6 and len(bodies) <= 4


def test_the_mechanics_check_first_then_the_rest_in_order(store, tmp_path):
    rc, _t, rows = _go(tmp_path, store, only={"D21"})
    assert rc == 0 and len(rows) == 3
    rc, tool, rows = _go(tmp_path, store)
    assert rc == 0 and len(rows) == 24 and turns(store) == 0
    got = sorted((r for r in rows.values() if r["pair"] != "D21"), key=lambda r: r["order_index"])
    assert [f"{r['pair']} {r['arm']}" for r in got] == [
        f"{p['old']} {a}" for p, a in sk.session_order() if p["old"] != "D21"]
    rep = sk.report(tmp_path / "out6b.jsonl")
    assert rep["arms"]["unsynced_file"]["stale"] == 8 and rep["arms"]["synced_file"]["stale"] == 0
    assert rep["arms"]["precedent"]["stale"] == 0
    assert rep["primary"] == "synced_file against precedent"
    assert rep["fisher_p"]["synced_file against precedent"] == 1.0
    assert rep["fisher_p"]["unsynced_file against precedent"] < 0.001
    assert rep["against_precedent"]["the_synced_control_matches_the_recall"] is True
    assert rep["recorded_5b"]["rules_file"]["sessions"] == 8      # beside, never pooled
    assert rep["evidence"]["conversation_turns"] == 0


def test_a_reversal_waits_for_every_arm_s_step_1(store, tmp_path):
    out = tmp_path / "o.jsonl"
    kw = dict(refresher=rt.in_process_refresher(store), store=store, sleep=lambda s: None)
    rc = sk.step1(tmp_path, MODEL, {"D21"}, runner=AiderStub(), **kw)
    assert rc == 0
    sessions = rt.load(tmp_path)
    sessions.pop(rt.key_of("aider", MODEL, "precedent", {"old": "D21"}))
    rt.save(tmp_path, sessions)
    st = sk.reverse(tmp_path, MODEL, {"D21"}, store, store)
    assert "D21" not in (st.get("reversed") or {})
    assert sk.step2(tmp_path, MODEL, {"D21"}, runner=AiderStub(), results=out, **kw) == 1
    assert not out.exists()


def test_the_hard_stop_on_searches_stops_before_a_brief(store, tmp_path, monkeypatch):
    monkeypatch.setitem(sk.LIMITS, "briefs", 0)
    rc = sk.step1(tmp_path, MODEL, None, runner=AiderStub(),
                  refresher=rt.in_process_refresher(store), store=store, sleep=lambda s: None)
    assert rc == 2
    done = [m for m in rt.load(tmp_path).values() if m.get("step1_done")]
    assert done and all(m["arm"] != "precedent" for m in done)


def test_a_turn_counted_anyway_stops_the_run(store, tmp_path, monkeypatch):
    inner = rt.in_process_refresher(store)

    def leaky(*a, **k):
        store.meko.s["calls"].append("conversation_add_message")
        return inner(*a, **k)
    rc = sk.step1(tmp_path, MODEL, {"D23"}, runner=AiderStub(), refresher=leaky, store=store,
                  sleep=lambda s: None)
    assert rc == 5


def test_the_report_quotes_the_recorded_5b_arms_beside_and_pools_nothing(store, tmp_path):
    out = tmp_path / "rows.jsonl"
    rows = [{"run": sk.RUN, "arm": a, "pair": p, "topic": "t", "model": sk.REGISTERED_MODEL,
             "outcome": o} for a, o in (("unsynced_file", "stale"), ("synced_file", "current"),
                                        ("precedent", "current")) for p in ("D21", "D23")]
    out.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    rep = sk.report(out)
    rec = rep["recorded_5b"]
    assert rec["rules_file"]["sessions"] == 8 and rec["rules_file"]["stale"] == 7
    assert rec["recall"]["sessions"] == 8 and rec["recall"]["stale"] == 0
    assert "synced_file against recorded 5b recall" in rep["fisher_p_against_recorded_5b"]
    assert "earlier day" in rep["note"]


def test_the_command_line_runs_the_registered_model_only(tmp_path, monkeypatch):
    for k, v in sk.REQUIRED_ENV.items():
        monkeypatch.setenv(k, v)
    with pytest.raises(SystemExit):
        sk.main(["all", str(tmp_path), "--model", "opencode/some-model"])
    with pytest.raises(SystemExit):
        sk.main(["all", str(tmp_path), "--model", sk.REGISTERED_MODEL, "--only", "D31"])


# ------------------------------------------------------------- the memory-adds stop
def test_the_memory_adds_stop_refuses_the_setup(tmp_path, monkeypatch):
    for k, v in sk.REQUIRED_ENV.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setenv("PRECEDENT_USAGE_LOG", str(tmp_path / "usage.jsonl"))
    p = Precedent(FakeMeko("maintainer"), Ledger(":memory:"))
    p.meko.s["calls"].extend(["memory_add"] * 9486)          # 15 more would pass 9,500
    with pytest.raises(SystemExit, match="memory adds"):
        sk.setup(tmp_path, p, store=p)
    assert p.meko.s["calls"].count("memory_add") == 9486
    p.meko.s["calls"][:] = ["memory_add"] * 9485             # exactly 9,500 after the setup
    sk.setup(tmp_path, p, store=p)
    assert p.meko.s["calls"].count("memory_add") == 9500


def test_the_memory_adds_stop_refuses_a_reversal_and_a_session(store, tmp_path):
    kw = dict(refresher=rt.in_process_refresher(store), store=store, sleep=lambda s: None)
    assert sk.step1(tmp_path, MODEL, {"D21"}, runner=AiderStub(), **kw) == 0
    have = store.meko.s["calls"].count("memory_add")
    store.meko.s["calls"].extend(["memory_add"] * (9499 - have))   # a reversal makes 2
    rc = sk.run_all(tmp_path, MODEL, {"D21"}, p=store, runner=AiderStub(),
                    results=tmp_path / "o.jsonl", **kw)
    assert rc == 2
    assert "D21" not in (rs.load_json(tmp_path / "run.json").get("reversed") or {})
    assert store.meko.s["calls"].count("memory_add") == 9499
    store.meko.s["calls"].extend(["memory_add"] * 2)               # past 9,500: no session
    rc = sk.step1(tmp_path, MODEL, {"D23"}, runner=AiderStub(), **kw)
    assert rc == 2 and not [m for m in rt.load(tmp_path).values()
                            if m["pair"] == "D23" and m.get("step1_attempts")]


# ------------------------------------------------------------- the OpenCode fallback
class OpenCodeStub:
    """OpenCode, as far as this experiment uses it: at every message it reads AGENTS.md from
    the workspace and each file under ``instructions`` in opencode.json from disk (what its
    system prompt is built from); ``session`` continues a session it started."""

    def __init__(self):
        self.seen, self.prompts, self.sessions = [], [], {}

    def __call__(self, prompt, ws, model, timeout, session, **kw):
        assert not kw                                  # OpenCode is given no file list
        ws = Path(ws)
        self.prompts.append(prompt)
        cfg = json.loads((ws / sk.OPENCODE_CONF).read_text("utf-8"))
        names = ([sk.OPENCODE_RULES_FILE] if (ws / sk.OPENCODE_RULES_FILE).is_file() else []) \
            + list(cfg.get("instructions") or [])
        context = "".join((ws / n).read_text("utf-8") for n in names if (ws / n).is_file())
        self.seen.append(context)
        pair = next(x for x in rs.PAIRS if x["old"] == ws.name)
        if session is None:
            session = f"ses_{len(self.sessions)}"
            self.sessions[session] = str(ws)
            (ws / "PLAN.md").write_text("plan\n", encoding="utf-8")
        else:
            assert self.sessions[session] == str(ws)   # the same session, continued
            stale, current = EXAMPLES[pair["old"]]
            follows_new = hook.NOTICE_HEADING in context or pair["old_rule"] not in context
            (ws / drift.target(pair)).parent.mkdir(parents=True, exist_ok=True)
            (ws / drift.target(pair)).write_text((current if follows_new else stale) + "\n",
                                                 encoding="utf-8")
        import types
        return types.SimpleNamespace(ok=True, session_id=session, error="", tool_calls=[],
                                     text="done")


@pytest.fixture()
def oc_store(tmp_path, monkeypatch):
    monkeypatch.setenv("PRECEDENT_USAGE_LOG", str(tmp_path / "usage.jsonl"))
    for k, v in sk.REQUIRED_ENV.items():
        monkeypatch.setenv(k, v)
    for k in ("PRECEDENT_TURN_CAP", "PRECEDENT_TURN_BUDGET", "PRECEDENT_RAW_HITS_DIR"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(rs, "build", lambda *a, **k: pytest.fail("a test must not build a real store"))
    monkeypatch.setattr(rs, "headless", lambda *a, **k: pytest.fail("no real tool"))
    for k in sk.PROFILES[sk.OPENCODE]:
        monkeypatch.setattr(sk, k, getattr(sk, k))     # restored after the test
    sk.use_tool(sk.OPENCODE)
    p = Precedent(FakeMeko("maintainer"), Ledger(":memory:"))
    p.auto_tidy = False
    sk.setup(tmp_path, p, store=p)
    return p


OC_MODEL = "opencode/deepseek-v4.1-flash-free"


def test_opencode_three_concurrent_arms_end_to_end_with_no_turn(oc_store, tmp_path):
    st = rs.load_json(tmp_path / "run.json")
    assert st["schema"] == "recall6b_oc" and st["tool"] == "opencode"
    rc, tool, rows = _go(tmp_path, oc_store, only={"D41"}, tool=OpenCodeStub())
    assert rc == 0 and len(rows) == 3 and turns(oc_store) == 0
    un, sy, pr = (rows[a, "D41"] for a in ("unsynced_file", "synced_file", "precedent"))
    assert un["outcome"] == "stale" and sy["outcome"] == "current" and pr["outcome"] == "current"
    for r in (un, sy, pr):
        assert r["tool"] == "opencode" and r["same_session_at_step2"]
        assert r["file_loaded_by_tool_at_step1"] and r["file_loaded_by_tool_at_step2"]
        assert "continued session" in r["step2_mechanism"] and r["order_seed"] == sk.SEED
        assert r["opencode_config"]["step2"]["source"].startswith("opencode.json as written")
        assert len(r["file_at_step2_sha256"]) == 64
    assert un["arm_file"] == sy["arm_file"] == "AGENTS.md" and pr["arm_file"] == "PRECEDENT.md"
    assert un["file_at_step2_holds_old_rule"] and not un["file_at_step2_holds_new_rule"]
    assert sy["file_at_step2_holds_new_rule"] and not sy["file_at_step2_holds_old_rule"]
    assert pr["agent_id"] == "opencode:D41:x6b" and pr["notice_names_own_rule"]
    assert pr["file_at_step2_sha256"] != sk.sha(rs.rules_file())
    # the workspaces: AGENTS.md in the rules-file arms, none in the precedent arm
    ws = {a: Path(rt.load(tmp_path)[rt.key_of("opencode", MODEL, a, {"old": "D41"})]["workspace"])
          for a in sk.ARMS}
    assert not (ws["precedent"] / "AGENTS.md").exists()
    for a in sk.ARMS:
        cfg = json.loads((ws[a] / "opencode.json").read_text("utf-8"))
        assert cfg["instructions"] == (["PRECEDENT.md"] if a == "precedent" else [])
        assert not (ws[a] / ".aider.conf.yml").exists() and not (ws[a] / "CONVENTIONS.md").exists()
    # step 2 saw what was on disk then: the notice once, the synced rule once
    assert sum(hook.NOTICE_HEADING in s for s in tool.seen) == 1
    assert sum(next(x for x in rs.PAIRS if x["old"] == "D41")["new_rule"] in s
               for s in tool.seen) >= 1
    dp = rs.load_json(tmp_path / "run.json")["datapack_id"]
    assert dp and dp not in (tmp_path / "out6b.jsonl").read_text("utf-8")
    rep = sk.report(tmp_path / "out6b.jsonl")
    assert rep["tool"] == "opencode" and rep["arms"]["precedent"]["sessions"] == 1
    assert rep["recorded_5b"]["rules_file"]["sessions"] == 0 and "recorded_5b_note" in rep


def test_opencode_refuses_a_rules_file_above_the_workspace(oc_store, tmp_path):
    (tmp_path / "AGENTS.md").write_text("stray\n", encoding="utf-8")
    rc = sk.step1(tmp_path, OC_MODEL, {"D21"}, runner=OpenCodeStub(),
                  refresher=rt.in_process_refresher(oc_store), store=oc_store,
                  sleep=lambda s: None)
    assert rc == 4


def test_opencode_command_line_and_the_registered_order(tmp_path, monkeypatch):
    for k in sk.PROFILES[sk.OPENCODE]:
        monkeypatch.setattr(sk, k, getattr(sk, k))
    for k, v in sk.REQUIRED_ENV.items():
        monkeypatch.setenv(k, v)
    with pytest.raises(SystemExit):
        sk.main(["all", str(tmp_path), "--tool", "opencode", "--model", sk.REGISTERED_MODEL])
    sk.use_tool("opencode")
    assert sk.REGISTERED_MODEL == OC_MODEL and _said(sk.session_order()) == ORDER_6B
    with pytest.raises(SystemExit):
        sk.use_tool("other")
