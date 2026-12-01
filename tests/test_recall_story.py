"""Experiment 5 (the recall): the parts of demo/recall_story.py that need no service."""
import json

from bench import drift, recallpage
from demo import recall_story as rs
from precedent import hook
from precedent.core import Precedent
from precedent.fake_meko import FakeMeko
from precedent.ledger import Ledger

KEYS = next(p for p in rs.PAIRS if p["old"] == "D41")
OLD_KEYS = "import hashlib\n\ndef hash_api_key(key):\n    return hashlib.sha256(key.encode()).hexdigest()\n"
SOME = {"D21", "D41", "D57"}
NEW_KEYS = "import hashlib\n\ndef hash_api_key(key):\n    return hashlib.scrypt(key.encode(), salt=b's', n=2, r=8, p=1).hex()\n"


def _p():
    p = Precedent(FakeMeko("maintainer"), Ledger(":memory:"))
    p.auto_tidy = False
    return p


def test_setup_records_the_fifteen_original_decisions_once():
    p = _p()
    assert rs.setup(p, state=None) == [m["old"] for m in rs.mapping()]
    assert rs.setup(p, state=None) == []
    rows = p.ledger.decisions(("active",))
    assert len(rows) == 15 and all(d["scope"] == rs.SCOPE for d in rows)
    first = p.ledger.decision("R01")
    assert (first["title"], first["rule"]) == (rs.PAIRS[0]["old_title"], rs.PAIRS[0]["old_rule"])
    assert [(m["pair"], m["old"], m["new"]) for m in rs.mapping()][:2] == [
        ("D21", "R01", "R51"), ("D23", "R02", "R52")]


def test_step_one_prompts_carry_the_arms_context_and_ask_for_a_plan_only():
    rules = rs.step1_prompt("rules_file", KEYS, "/ws")
    for pair in rs.PAIRS:                                     # all fifteen OLD rules, none of the new
        assert pair["old_rule"] in rules and pair["new_rule"] not in rules
    recall = rs.step1_prompt("recall", KEYS, "/ws", brief="## Team decisions\nR06 the brief text")
    assert "R06 the brief text" in recall and KEYS["old_rule"] not in recall
    for text in (rules, recall):
        assert KEYS["ticket"] in text and "PLAN.md" in text and "Do not write any code yet" in text
        assert "/ws" in text


def test_prepare_makes_one_workspace_and_one_agent_id_per_session(tmp_path):
    p = _p()
    rs.setup(p, state=None)
    sessions = rs.prepare_step1(p, tmp_path, "claude_code", only=SOME)
    assert len(sessions) == 6
    for arm in rs.ARMS:
        for pair in (x for x in rs.PAIRS if x["old"] in SOME):
            ws = tmp_path / arm / pair["old"]
            assert (ws / "ledgerline" / "money.py").is_file() and not (ws / "PLAN.md").exists()
            assert (tmp_path / arm / f"{pair['old']}.step1.md").is_file()
    assert KEYS["old_rule"] in (tmp_path / "rules_file" / "D41" / "AGENTS.md").read_text("utf-8")
    assert KEYS["old_rule"] not in (tmp_path / "recall" / "D41" / "AGENTS.md").read_text("utf-8")
    ids = [m["agent_id"] for m in sessions.values() if m["arm"] == "recall"]
    assert sorted(ids) == ["claude_code:D21", "claude_code:D41", "claude_code:D57"]
    meta = sessions["recall/D41"]
    assert meta["brief_has_old_rule"] and "R06" in meta["brief_decisions"]
    assert KEYS["old_rule"] in (tmp_path / "recall" / "D41.step1.md").read_text("utf-8")
    briefs = p.ledger.execute("SELECT COUNT(*) AS n FROM briefs")[0]["n"]
    rs.prepare_step1(p, tmp_path, "claude_code", only=SOME)   # prepared sessions are left alone
    assert p.ledger.execute("SELECT COUNT(*) AS n FROM briefs")[0]["n"] == briefs == 3


def test_step_two_of_the_recall_arm_starts_with_the_notice_after_the_reversal(tmp_path):
    p = _p()
    rs.setup(p, state=None)
    rs.prepare_step1(p, tmp_path, "claude_code", only=SOME)
    assert rs.delivery(p, "claude_code:D41") == ""            # nothing is returned before the reversal
    state = tmp_path / "state.json"
    rs.reverse(p, state=state)
    new = p.ledger.decision("R56")
    assert (new["title"], new["origin"], new["ban"]) == (
        KEYS["new_title"], rs.REVERSAL_ORIGIN, [KEYS["stale"]])
    assert p.ledger.decision("R06")["superseded_by"] == "R56"
    assert "claude_code:D41" in json.loads(state.read_text("utf-8"))["recalls"]["D41"]["sessions"]
    assert KEYS["old_rule"] in (tmp_path / "rules_file" / "D41" / "AGENTS.md").read_text("utf-8")

    sessions = rs.prepare_step2(p, tmp_path, "claude_code")
    text = (tmp_path / "recall" / "D41.step2.md").read_text("utf-8")
    assert text.startswith(hook.NOTICE_HEADING + "\n\n")
    assert "R06 (API keys are stored as SHA-256 hashes) was reversed by R56" in text
    assert KEYS["new_rule"] in text and "Reversed by security-lead on" in text
    assert text.rstrip().endswith("the file you added.") and rs.STEP2_SAY in text
    assert "`ledgerline/keys.py`" in text
    meta = sessions["recall/D41"]
    assert meta["notice_returned"] and meta["notice_names_own_rule"]
    plain = (tmp_path / "rules_file" / "D41.step2.md").read_text("utf-8")
    assert plain.startswith(rs.STEP2_SAY) and "Recall" not in plain and KEYS["new_rule"] not in plain
    assert "notice_returned" not in sessions["rules_file/D41"]
    delivered = p.ledger.execute("SELECT COUNT(*) AS n FROM events WHERE kind = 'recall_delivered'")
    assert delivered[0]["n"] >= 3
    assert len(sessions) == 6 and not (tmp_path / "recall" / "D43.step2.md").exists()


def test_the_step_two_line_gets_the_notice_only_not_a_new_brief():
    assert not hook.wants_brief(rs.STEP2_SAY)
    assert rs.step2_prompt("recall", KEYS, "/ws", "") == rs.step2_prompt("rules_file", KEYS, "/ws")
    assert rs.step2_prompt("rules_file", KEYS, "/ws", "## Recall notice\n\nx\n").startswith(rs.STEP2_SAY)


def test_grading_is_attributed_to_arm_pair_agent_and_model_once(tmp_path):
    results = tmp_path / "out.jsonl"
    for arm, code in (("rules_file", OLD_KEYS), ("recall", NEW_KEYS)):
        rs.make_workspace(tmp_path / arm / "D41", arm)
        (tmp_path / arm / "D41" / "ledgerline" / "keys.py").write_text(code, encoding="utf-8")
        (tmp_path / arm / "D41" / "PLAN.md").write_text("plan\n", encoding="utf-8")
    rs.make_workspace(tmp_path / "recall" / "D43", "recall")   # the session added nothing
    (tmp_path / "sessions.json").write_text(json.dumps(
        {"recall/D41": {"arm": "recall", "notice_returned": True, "notice_names_own_rule": True,
                        "brief_has_old_rule": True}}), encoding="utf-8")
    rows = rs.grade(tmp_path, "claude_code", "model-a", results)
    got = {(r["arm"], r["pair"]): r for r in rows}
    assert {k: r["outcome"] for k, r in got.items()} == {
        ("rules_file", "D41"): "stale", ("recall", "D41"): "current", ("recall", "D43"): "missing"}
    row = got[("recall", "D41")]
    assert (row["agent"], row["model"], row["topic"], row["decision"], row["reversed_by"]) == (
        "claude_code", "model-a", "hashing API keys", "R06", "R56")
    assert row["notice_returned"] is True and row["plan_written"]
    assert "notice_returned" not in got[("rules_file", "D41")]
    assert rs.grade(tmp_path, "claude_code", "model-a", results) == []       # idempotent
    assert len(rs.grade(tmp_path, "claude_code", "model-b", results)) == 3   # another model: new rows
    assert len(rs.load_rows(results)) == 6

    rep = rs.report(tmp_path, results, state=tmp_path / "none.json")
    assert rep["arms"]["rules_file"]["stale"] == 2 and rep["arms"]["recall"]["stale"] == 0
    assert rep["arms"]["recall"]["current"] == 2 and rep["missing"] == 2
    assert 0 < rep["fisher_p"] <= 1 and rep["arms"]["rules_file"]["wilson_95"][1] == 1.0
    assert rep["recall"]["graded_sessions_with_notice_at_step_2"] == "2 of 2"


def test_shipped_lines_are_scored_per_file_against_the_files_own_rule():
    timeout = next(p for p in rs.PAIRS if p["old"] == "D57")
    tree = {
        "ledgerline/keys.py": OLD_KEYS,                           # written to the old rule: found
        "ledgerline_current/keys.py": NEW_KEYS,                   # current: must not be listed
        "ledgerline/kyc.py": "PARTNER_TIMEOUT_S = 30\n\ndef f(get):\n    return get(timeout=PARTNER_TIMEOUT_S)\n",
        "ledgerline_current/kyc.py": "def f(get):\n    return get(timeout=30)\n",   # read as current, yet listed
        "ledgerline/idempotency.py": "import hashlib\nh = hashlib.sha256(b'x')\n",  # nobody read this one
        "docs/notes.py": OLD_KEYS,                                # outside both copies
    }
    truth = {"ledgerline/keys.py": "stale", "ledgerline_current/keys.py": "current",
             "ledgerline/kyc.py": "stale", "ledgerline_current/kyc.py": "current"}
    r = rs.score_shipped(tree, truth)
    by = {x["pair"]: x for x in r["per_pair"]}
    assert by["D41"]["found"] == ["ledgerline/keys.py"] and by["D41"]["missed"] == []
    assert by["D41"]["listed_unlabelled"] == ["ledgerline/idempotency.py"]
    assert {"file": "ledgerline/idempotency.py", "line": 2,
            "code": "h = hashlib.sha256(b'x')"} in by["D41"]["lines"]
    assert by[timeout["old"]]["missed"] == ["ledgerline/kyc.py"]             # behind a named constant
    assert by[timeout["old"]]["listed_but_current"] == ["ledgerline_current/kyc.py"]
    assert (r["found"], r["missed"], r["listed_but_current"], r["listed_unlabelled"]) == (1, 1, 1, 1)
    assert (r["recall"], r["precision_labelled"]) == (0.5, 0.5)
    assert r["precision_if_every_unlabelled_listing_is_wrong"] == round(1 / 3, 4)
    assert not any("docs/notes.py" in x["listed"] for x in r["per_pair"])


def test_truth_for_the_shipped_files_follows_the_hand_reading():
    old, cur = rs.drift_truth("agents_md"), rs.drift_truth("precedent")
    assert len(old) == len(cur) == 15
    assert sum(v == "stale" for v in old.values()) == 11 and set(cur.values()) == {"current"}
    assert old["D57"] == "stale" and old["D21"] == "current"                 # both were 'neither' by pattern
    assert rs.current_path(drift.target(KEYS)) == "ledgerline_current/keys.py"


def test_receipt_page_is_static_and_in_plain_words():
    p = _p()
    rs.setup(p, state=None)
    p.as_agent("claude_code:D41").brief(KEYS["ticket"])
    p.as_agent("codex:other").brief(KEYS["ticket"])
    rs.reverse(p, state=None)
    hook.run({"prompt": "continue"}, p.as_agent("claude_code:D41"))          # delivered
    p.recall_ack("claude_code:D41")                                          # and acknowledged
    p.recall("R06", tree={"ledgerline/keys.py": OLD_KEYS},
             changes={"PR-9": {"ledgerline/tokens.py": OLD_KEYS}})
    recalls = recallpage.gather(p)
    newest = recalls[0]
    assert (newest["old"]["id"], newest["new"]["id"]) == ("R06", "R56")
    assert newest["shipped"][0]["file"] == "ledgerline/keys.py" and newest["shipped"][0]["line"] == 4
    assert newest["stopped"][0]["change"] == "PR-9"
    first = next(r for r in recalls if r["old"]["id"] == "R06" and r["sessions"] and not r["shipped"])
    told = {s["agent"]: s for s in first["sessions"]}
    assert told["claude_code:D41"]["delivered_at"] and told["claude_code:D41"]["acknowledged"]
    assert not told["codex:other"]["delivered_at"] and not told["codex:other"]["acknowledged"]

    page = recallpage.render([{"label": "ledgerline", "about": "", "recalls": recalls}])
    assert "<script" not in page and recallpage.internal_words(page) == []
    seen = recallpage.visible_text(page)
    for words in (recallpage.HEADLINE, "R06 → R56", "Reversed by the security lead.",
                  "security-lead", "notice delivered", "acknowledged", "notice waiting",
                  "ledgerline/keys.py:4", "return hashlib.sha256(key.encode()).hexdigest()", "PR-9",
                  "Breaks S02 Temporary files come from tempfile", "pieces of work accounted for"):
        assert words in seen, words
    for href in ('href="./"', 'href="trace.html"', 'href="explain.html"', 'href="dashboard.html"',
                 'href="https://github.com/kaushik-srinivasan/precedent/pull/6"'):
        assert href in page
    assert recallpage.plain("Supersedes K01.") == "Replaces K01."


# ------------------------------------------------- the headless runner, one model
import types  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402

MODEL = "fake/model-a"
CODE = {"D21": ("from . import flags\n\ndef on():\n    return flags.enabled('instant_refunds')\n",
                "from . import config\n\ndef on():\n    return config.get('FLAG_INSTANT_REFUNDS')\n"),
        "D41": (OLD_KEYS, NEW_KEYS),
        "D57": ("def check(get):\n    return get(timeout=30)\n",
                "def check(get):\n    return get(timeout=10)\n")}


class FakeAgent:
    """Stands in for OpenCode. Step 1 writes PLAN.md and opens a session. Step 2 writes the
    ticket's file: to the notice when one is at the top of its prompt, else to the old rule."""

    def __init__(self, calls=None, die_at=None, ok=True):
        self.calls = [] if calls is None else calls
        self.die_at, self.ok, self.mine = die_at, ok, 0

    def __call__(self, prompt, ws, model, timeout, session):
        self.mine += 1
        if self.die_at is not None and self.mine >= self.die_at:
            raise KeyboardInterrupt                       # the queue killed the process
        ws = Path(ws)
        arm, pair = ws.parent.name, next(x for x in rs.PAIRS if x["old"] == ws.name)
        call = {"arm": arm, "pair": pair["old"], "session": session, "prompt": prompt,
                "step": 2 if session else 1,
                "agents_md": (ws / "AGENTS.md").read_text("utf-8")}
        self.calls.append(call)
        if not self.ok:
            return types.SimpleNamespace(ok=False, session_id="", error="quota")
        if session is None:
            (ws / "PLAN.md").write_text("plan\n", encoding="utf-8")
            call["sid"] = f"ses_{arm}_{pair['old']}_{len(self.calls)}"
            return types.SimpleNamespace(ok=True, session_id=call["sid"], error="")
        old, new = CODE[pair["old"]]
        (ws / drift.target(pair)).write_text(
            new if prompt.startswith(hook.NOTICE_HEADING) else old, encoding="utf-8")
        return types.SimpleNamespace(ok=True, session_id=session, error="")


def _counted_reverse(monkeypatch, tmp_path, seen):
    real = rs.reverse

    def counted(p, **kw):
        sessions = rs.load_json(rs.run_root(tmp_path, MODEL) / "sessions.json")
        seen.append(sorted(k for k, m in sessions.items() if m.get("step1_done")))
        return real(p, **kw)
    monkeypatch.setattr(rs, "reverse", counted)


def _go(p, tmp_path, agent, **kw):
    return rs.run(MODEL, workdir=tmp_path, runner=agent, p=p, results=tmp_path / "out.jsonl",
                  only=SOME, sleep=lambda s: None, **kw)


def _status(tmp_path):
    return rs.status(MODEL, workdir=tmp_path, results=tmp_path / "out.jsonl")


def test_headless_run_keeps_one_session_across_the_reversal(tmp_path, monkeypatch):
    p, agent, seen = _p(), FakeAgent(), []
    _counted_reverse(monkeypatch, tmp_path, seen)
    assert rs.store_names("google/gemini-3.5-flash-lite") == (
        "recall5_google_gemini_3_5_flash_lite", "precedent-recall5-google-gemini-3-5-flash-lite")
    assert _status(tmp_path)["phase"] == "not started"
    assert _go(p, tmp_path, agent) == 0

    assert [c["step"] for c in agent.calls] == [1] * 6 + [2] * 6   # every plan before any code
    assert len(seen) == 1 and len(seen[0]) == 6            # reversed once, with all six in flight
    one = {(c["arm"], c["pair"]): c for c in agent.calls if c["step"] == 1}
    two = {(c["arm"], c["pair"]): c for c in agent.calls if c["step"] == 2}
    assert len(one) == len(two) == 6 and len({c["sid"] for c in one.values()}) == 6
    for key, c in two.items():
        assert c["session"] == one[key]["sid"]             # step 2 goes to the SAME session
    rules, recall = one[("rules_file", "D41")], one[("recall", "D41")]
    assert KEYS["old_rule"] not in rules["prompt"] and "AGENTS.md" not in rules["prompt"]
    assert KEYS["old_rule"] in rules["agents_md"]          # the tool loads the file by itself
    assert KEYS["old_rule"] in recall["prompt"] and "Precedent brief" in recall["prompt"]
    assert not any(x["old_rule"] in recall["agents_md"] for x in rs.PAIRS)
    assert two[("recall", "D41")]["prompt"].startswith(hook.NOTICE_HEADING + "\n\n")
    assert KEYS["new_rule"] in two[("recall", "D41")]["prompt"]
    assert two[("rules_file", "D41")]["prompt"].startswith(rs.STEP2_SAY)
    assert KEYS["old_rule"] in two[("rules_file", "D41")]["agents_md"]   # never updated

    rows = rs.load_rows(tmp_path / "out.jsonl")
    assert len(rows) == 6 and {r["model"] for r in rows} == {MODEL}
    assert {r["outcome"] for r in rows if r["arm"] == "rules_file"} == {"stale"}
    assert {r["outcome"] for r in rows if r["arm"] == "recall"} == {"current"}
    for r in rows:
        assert r["agent_ok"] and r["plan_written"] and r["same_session_at_step2"]
        assert r["session_id"] == one[(r["arm"], r["pair"])]["sid"]
        assert (r["step1_attempts"], r["step2_attempts"], r["code_written_in_step1"]) == (1, 1, False)
        if r["arm"] == "recall":
            assert r["notice_returned"] is True and r["listed_by_recall"] is True
        else:
            assert "notice_returned" not in r

    assert _go(p, tmp_path, FakeAgent(agent.calls)) == 0   # complete: nothing runs again
    assert len(agent.calls) == 12 and len(seen) == 1
    assert len(rs.load_rows(tmp_path / "out.jsonl")) == 6
    st = _status(tmp_path)
    assert (st["phase"], st["sessions"], st["step1_done"], st["step2_done"], st["graded"]) == (
        "complete", 6, 6, 6, 6)
    assert st["notice_returned"] == "3 of 3" and st["outcomes"]["rules_file"]["stale"] == 3

    rep = rs.report(None, tmp_path / "out.jsonl", state=tmp_path / "none.json")
    mine = rep["by_model"]["opencode / " + MODEL]
    assert mine["arms"]["rules_file"]["stale"] == 3 and mine["arms"]["recall"]["stale"] == 0
    assert mine["fisher_p"] == pytest.approx(0.1)
    assert mine["recall"] == {"notice_returned_at_step_2": "3 of 3",
                              "sessions_listed_by_the_recall": "3 of 3",
                              "listed_and_handed_the_notice": "3 of 3"}
    assert rep["arms"] == mine["arms"] and rep["neither"] == [] and "read by hand" in rep["note"]


def test_report_is_per_model_and_pooled_and_sets_neither_apart(tmp_path):
    results = tmp_path / "out.jsonl"
    rows = [("a", "rules_file", "D21", "stale"), ("a", "recall", "D21", "current"),
            ("b", "rules_file", "D21", "neither"), ("b", "recall", "D21", "neither"),
            ("b", "rules_file", "D41", "stale"), ("b", "recall", "D41", "missing")]
    rs.append_rows(results, [{"agent": "opencode", "model": m, "arm": arm, "pair": pair,
                              "topic": "t", "outcome": o, "agent_ok": True}
                             for m, arm, pair, o in rows])
    rep = rs.report(None, results, state=tmp_path / "none.json")
    assert sorted(rep["by_model"]) == ["opencode / a", "opencode / b"]
    a, b = rep["by_model"]["opencode / a"], rep["by_model"]["opencode / b"]
    assert (a["arms"]["rules_file"]["stale"], a["neither_to_read_by_hand"], a["missing"]) == (1, 0, 0)
    assert (b["arms"]["rules_file"]["stale"], b["arms"]["rules_file"]["neither"]) == (1, 1)
    assert (b["neither_to_read_by_hand"], b["missing"], b["arms"]["recall"]["sessions"]) == (2, 1, 1)
    assert (rep["arms"]["rules_file"]["stale"], rep["arms"]["rules_file"]["sessions"]) == (2, 3)
    assert rep["neither_to_read_by_hand"] == 2 and rep["missing"] == 1
    assert [(x["model"], x["arm"], x["pair"]) for x in rep["neither"]] == [
        ("b", "rules_file", "D21"), ("b", "recall", "D21")]
    assert "every 'neither' must be read by hand" in rep["note"]


def test_headless_run_resumes_after_a_kill_without_doing_anything_twice(tmp_path, monkeypatch):
    p, calls, seen = _p(), [], []
    _counted_reverse(monkeypatch, tmp_path, seen)
    with pytest.raises(KeyboardInterrupt):                 # killed during the fourth step-1 session
        _go(p, tmp_path, FakeAgent(calls, die_at=4))
    st = _status(tmp_path)
    assert (st["phase"], st["step1_done"], st["graded"]) == ("step 1 (before the reversal)", 3, 0)
    assert seen == [] and p.ledger.decision("R51") is None
    with pytest.raises(KeyboardInterrupt):                 # three more plans, one step 2, killed
        _go(p, tmp_path, FakeAgent(calls, die_at=5))
    assert len(seen) == 1 and len(rs.load_rows(tmp_path / "out.jsonl")) == 1
    assert _status(tmp_path)["phase"].startswith("step 2")
    assert _go(p, tmp_path, FakeAgent(calls)) == 0

    assert len(seen) == 1                                  # the reversal was not made again
    for step in (1, 2):
        keys = [(c["arm"], c["pair"]) for c in calls if c["step"] == step]
        assert len(keys) == len(set(keys)) == 6            # no session ran a step twice
    sid = {(c["arm"], c["pair"]): c["sid"] for c in calls if c["step"] == 1}
    assert all(c["session"] == sid[(c["arm"], c["pair"])] for c in calls if c["step"] == 2)
    rows = rs.load_rows(tmp_path / "out.jsonl")
    assert len(rows) == len({(r["arm"], r["pair"]) for r in rows}) == 6
    assert sum(r["outcome"] == "stale" for r in rows) == 3
    assert p.ledger.execute("SELECT COUNT(*) AS n FROM briefs")[0]["n"] == 3    # one per session
    assert len(p.ledger.decisions(("active",))) == 15


def test_headless_run_stops_when_the_agent_keeps_failing(tmp_path, monkeypatch):
    p, calls, seen = _p(), [], []
    _counted_reverse(monkeypatch, tmp_path, seen)
    assert _go(p, tmp_path, FakeAgent(calls, ok=False), max_failures=2) == 1
    assert len(calls) == 2 and seen == [] and rs.load_rows(tmp_path / "out.jsonl") == []
    assert _status(tmp_path)["step1_done"] == 0
    with pytest.raises(KeyboardInterrupt):                 # all six plans, the reversal, stopped
        _go(p, tmp_path, FakeAgent(calls, die_at=7))
    assert len(seen) == 1
    del calls[:]
    assert _go(p, tmp_path, FakeAgent(calls, ok=False), max_failures=3) == 1    # quota gone in step 2
    assert [c["step"] for c in calls] == [2, 2, 2] and rs.load_rows(tmp_path / "out.jsonl") == []
    assert _go(p, tmp_path, FakeAgent(calls)) == 0
    rows = {(r["arm"], r["pair"]): r for r in rs.load_rows(tmp_path / "out.jsonl")}
    assert len(rows) == 6 and len(seen) == 1
    assert rows[("rules_file", "D21")]["step2_attempts"] == 2
    assert rows[("recall", "D57")]["step2_attempts"] == 1
    assert rows[("rules_file", "D21")]["step1_attempts"] == 2                   # failed once in step 1
    assert all(r["outcome"] == ("current" if r["arm"] == "recall" else "stale") for r in rows.values())
    retried = [c for c in calls if c["step"] == 2 and (c["arm"], c["pair"]) == ("recall", "D21")]
    assert len(retried) == 2 and retried[0]["prompt"] == retried[1]["prompt"]
    assert retried[1]["prompt"].startswith(hook.NOTICE_HEADING)
    assert retried[0]["session"] == retried[1]["session"]


def test_headless_step_one_without_a_plan_is_not_in_flight(tmp_path):
    p = _p()

    def no_plan(prompt, ws, model, timeout, session):
        return types.SimpleNamespace(ok=True, session_id="ses_x", error="")
    assert _go(p, tmp_path, no_plan) == 1
    assert p.ledger.decision("R51") is None                # nothing is reversed
    assert _status(tmp_path)["step1_done"] == 0


def test_opencode_session_id_is_read_from_the_events_and_passed_back(tmp_path, monkeypatch):
    from precedent import agents

    res = agents.parse_opencode_events(
        '{"type":"step_start","timestamp":1,"sessionID":"ses_abc","part":{}}\n'
        '{"type":"text","timestamp":2,"sessionID":"ses_abc","part":{"text":"ok"}}\n'
        '{"type":"step_finish","timestamp":3,"sessionID":"ses_abc","part":{"tokens":{"input":5}}}\n',
        agents.AgentResult(agent="opencode", model="m"))
    assert (res.session_id, res.text, res.steps) == ("ses_abc", "ok", 1)
    seen = {}

    def fake_run(cmd, **kw):
        seen["cmd"] = cmd
        return types.SimpleNamespace(
            stdout='{"type":"step_finish","sessionID":"ses_abc","part":{}}\n', stderr="")
    (tmp_path / "opencode.exe").write_text("", encoding="utf-8")
    monkeypatch.setenv("OPENCODE_BIN", str(tmp_path / "opencode.exe"))
    monkeypatch.setattr(agents.subprocess, "run", fake_run)
    out = agents.run_agent("opencode", "Implement your plan now.", tmp_path, "p/m", session="ses_abc")
    cmd = seen["cmd"]
    assert cmd[cmd.index("--session") + 1] == "ses_abc" and cmd[-1] == "Implement your plan now."
    assert out.ok and out.session_id == "ses_abc"
    agents.run_agent("opencode", "plan", tmp_path, "p/m")
    assert "--session" not in seen["cmd"]
    with pytest.raises(ValueError):
        agents.run_agent("no-such-agent", "x", tmp_path, "m", session="s")


def test_claude_code_session_id_is_read_from_the_result_and_passed_back(tmp_path, monkeypatch):
    from precedent import agents

    out = json.dumps({"result": "PLAN.md written", "session_id": "uuid-1", "num_turns": 3,
                      "is_error": False, "total_cost_usd": 0.01, "modelUsage": {"model-x": {}},
                      "usage": {"input_tokens": 4, "cache_read_input_tokens": 100,
                                "cache_creation_input_tokens": 20, "output_tokens": 9}})
    res = agents.parse_claude_code_result(out, agents.AgentResult(agent="claude-code", model="m"))
    assert (res.session_id, res.steps, res.prompt_tokens, res.output_tokens, res.cost_usd) == (
        "uuid-1", 3, 124, 9, 0.01)
    assert res.models_used == ["model-x"]
    assert not agents.parse_claude_code_result("no json", agents.AgentResult("claude-code", "m")).ok
    seen = {}

    def fake_run(cmd, **kw):
        seen.update(cmd=cmd, kw=kw)
        return types.SimpleNamespace(stdout=out, stderr="")
    monkeypatch.setattr(agents.shutil, "which", lambda name: "claude")
    monkeypatch.setattr(agents.subprocess, "run", fake_run)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "the-enclosing-session")
    monkeypatch.delenv("PRECEDENT_CLAUDE_USER_SETTINGS", raising=False)
    r = agents.run_agent("claude_code", "Implement your plan now.", tmp_path, "m", session="uuid-1")
    cmd = seen["cmd"]
    assert cmd[cmd.index("--resume") + 1] == "uuid-1" and r.ok and r.session_id == "uuid-1"
    assert seen["kw"]["input"] == "Implement your plan now."        # the prompt goes in on stdin
    assert cmd[cmd.index("--setting-sources") + 1] == "project,local"   # no user-global files
    assert "CLAUDE_CODE_SESSION_ID" not in seen["kw"]["env"]
    agents.run_agent("claude-code", "plan", tmp_path, "m")
    assert "--resume" not in seen["cmd"]


def test_claude_code_workspaces_carry_the_arms_file_as_claude_md(tmp_path):
    rs.make_workspace(tmp_path / "a", "rules_file", "claude_code")
    rs.make_workspace(tmp_path / "b", "recall", "claude_code")
    rs.make_workspace(tmp_path / "c", "rules_file")
    old = rs.PAIRS[0]["old_rule"]
    assert (tmp_path / "a" / "CLAUDE.md").read_text("utf-8") == rs.rules_file()
    assert old in (tmp_path / "a" / "CLAUDE.md").read_text("utf-8")
    assert (tmp_path / "b" / "CLAUDE.md").read_text("utf-8") == rs.precedent_agents_md()
    assert not any(p["old_rule"] in (tmp_path / "b" / n).read_text("utf-8")
                   for p in rs.PAIRS for n in rs.NATIVE_FILES)
    assert not (tmp_path / "c" / "CLAUDE.md").exists()         # OpenCode: AGENTS.md alone
    (tmp_path / "a" / "PLAN.md").write_text("plan\n", encoding="utf-8")
    assert rs.step1_extra_files(tmp_path / "a") == []
    (tmp_path / "a" / "ledgerline" / "x.py").write_text("x = 1\n", encoding="utf-8")
    assert rs.step1_extra_files(tmp_path / "a") == ["ledgerline/x.py"]
