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
                 'href="https://github.com/kaushik-srinivasan/precedent/pull/5"'):
        assert href in page
    assert recallpage.plain("Supersedes K01.") == "Replaces K01."
