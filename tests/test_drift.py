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
