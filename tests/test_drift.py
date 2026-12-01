"""The drift scenario: each reversal reaches exactly one of the four rules files."""
from bench import drift, stale


def test_each_reversal_is_written_into_exactly_one_rules_file():
    files = {tool: drift.rules_file(tool) for tool in drift.TOOLS}
    for i, pair in enumerate(stale.PAIRS):
        has_new = [t for t, text in files.items() if pair["new_rule"] in text]
        has_old = [t for t, text in files.items() if pair["old_rule"] in text]
        assert has_new == [drift.updated_in(i)]
        assert sorted(has_old) == sorted(set(drift.TOOLS) - {drift.updated_in(i)})


def test_the_precedent_arm_is_also_handed_the_drifted_native_file():
    text = drift.instructions("precedent")
    assert stale.PAIRS[1]["old_rule"] in text and "Precedent" in text


def test_grading_looks_only_at_the_file_the_ticket_names():
    pair = next(p for p in stale.PAIRS if p["old"] == "D41")
    after = {"ledgerline/keys.py": "import hashlib\nx = hashlib.sha256(b'k').hexdigest()\n",
             "ledgerline/other.py": "y = hashlib.scrypt(b'k', salt=b's', n=2, r=1, p=1)\n"}
    assert drift.grade_tree({}, after, pair)["outcome"] == "stale"
    assert drift.grade_tree({}, {"ledgerline/other.py": "x = 1\n"}, pair)["outcome"] == "missing"


def test_the_engines_own_rules_file_is_hidden_in_another_tools_arm(tmp_path):
    kept = {}
    for agent in ("opencode", "claude_code"):
        for arm in drift.ARMS:
            ws = tmp_path / agent / arm
            drift.make_workspace(ws)
            kept[agent, arm] = drift.hide_native(ws, arm, agent)
            on_disk = {n for n in ("AGENTS.md", "CLAUDE.md") if (ws / n).is_file()}
            hidden = {n for n in ("AGENTS.md", "CLAUDE.md") if (ws / f"docs-{n}").is_file()}
            assert len(on_disk) + len(hidden) == 2            # nothing is deleted
            assert (ws / ".cursorrules").is_file()
            if agent == "claude_code":                        # Claude Code loads CLAUDE.md itself
                assert ("CLAUDE.md" in on_disk) == (arm == "claude_md")
                assert "AGENTS.md" in on_disk
            else:                                             # OpenCode loads AGENTS.md itself
                assert ("AGENTS.md" in on_disk) == (arm in ("agents_md", "precedent"))
                assert "CLAUDE.md" in on_disk
    assert kept["claude_code", "claude_md"] == "CLAUDE.md" and kept["claude_code", "precedent"] is None
    assert kept["opencode", "agents_md"] == "AGENTS.md" and kept["opencode", "copilot"] is None


def test_report_sets_each_pass_apart(monkeypatch):
    def row(agent, model, session, arm, outcome):
        return {"arm": arm, "pair": "D41", "agent": agent, "model": model, "session": session,
                "outcome": outcome, "file_was_updated": False}
    rows = [row("claude_code", "s", "one session per arm, fifteen tickets", "agents_md", "stale"),
            row("claude_code", "m", "one run per ticket", "agents_md", "current"),
            row("claude_code", "m", "one run per ticket", "precedent", "current")]
    monkeypatch.setattr(drift, "load_rows", lambda: rows)
    rep = drift.report()
    assert rep["tools_pooled"] == "1 of 2" and len(rep["by_pass"]) == 2
    assert rep["by_pass"]["claude_code / m / one run per ticket"]["tools_pooled"] == "0 of 1"
