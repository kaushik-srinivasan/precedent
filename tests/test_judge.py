"""The model judge can waive a flagged line with a reason; it can never hide a real break."""
import json

from precedent import judge
from precedent.core import Precedent
from precedent.fake_meko import FakeMeko
from precedent.ledger import Ledger

CODE = {"plugins/x/src/index.ts": "export default createBackendPlugin({});\n",
        "plugins/x/src/util.ts": "export default function helper() {}\n"}


def _p():
    p = Precedent(FakeMeko("maintainer"), Ledger(":memory:"))
    p.learn("Avoid default exports", "We will stop using default exports except when absolutely necessary.",
            scope=["plugins/*"], ban=[r"^\s*export\s+default\b"], decision_id="A3", status="active")
    return p


def test_an_exception_is_waived_with_its_reason_and_a_break_still_blocks():
    def model(prompt):
        assert "except when absolutely necessary" in prompt      # the judge sees the decision's text
        return json.dumps([{"n": 1, "verdict": "exception", "reason": "plugin entry point"},
                           {"n": 2, "verdict": "break", "reason": "ordinary helper"}])
    r = _p().review({}, CODE, "PR-9", judge=model)
    assert r.verdict == "block"
    assert [f["file"] for f in r.findings] == ["plugins/x/src/util.ts"]
    assert [w["file"] for w in r.waived] == ["plugins/x/src/index.ts"]
    assert "Waived by the model judge" in r.report and "plugin entry point" in r.report


def test_all_exceptions_pass_and_garbage_from_the_model_blocks():
    both = json.dumps([{"n": 1, "verdict": "exception", "reason": "a"},
                       {"n": 2, "verdict": "exception", "reason": "b"}])
    assert _p().review({}, CODE, "PR-9", judge=lambda _p: both).verdict == "pass"
    r = _p().review({}, CODE, "PR-9", judge=lambda _p: "I think it is fine")
    assert r.verdict == "block" and len(r.findings) == 2 and not r.waived


def test_opinions_keep_order_and_ignore_unknown_verdicts():
    items = [{"decision_id": "A3", "title": "t", "rule": "r", "file": "f", "code": "c"}] * 3
    ops = judge.opinions(lambda _p: '[{"n": 3, "verdict": "exception", "reason": "x"}, '
                                    '{"n": 1, "verdict": "fine"}, {"n": 9, "verdict": "break"}]', items)
    assert [o["verdict"] for o in ops] == ["unclear", "unclear", "exception"]


def test_a_brief_never_quotes_the_record_of_a_superseded_decision_whatever_its_id_looks_like():
    p = Precedent(FakeMeko("maintainer"), Ledger(":memory:"))
    p.learn("API keys are stored as SHA-256 hashes", "Store only hashlib.sha256(key).hexdigest() of a key.",
            scope=["ledgerline/**/*.py"], decision_id="K01", status="active",
            when="code stores a merchant API key")
    p.promote("K01")                       # publishes a one-page record to the knowledge base
    p.supersede("K01", "API keys are stored with scrypt", "Hash merchant API keys with hashlib.scrypt.",
                decision_id="K02", when="code stores a merchant API key")
    b = p.brief("Add keys.py with hash_api_key so only a hashed copy of each merchant API key is kept")
    assert "K02" in b.decision_ids and "K01" not in b.decision_ids
    assert "SHA-256 hashes" not in b.text and "Decision K01" not in b.text
