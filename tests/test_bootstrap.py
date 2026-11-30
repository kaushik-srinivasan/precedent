"""Bootstrapping a ledger from a repository's own ADRs, guides and review comments."""
import json

from precedent import bootstrap, cli
from precedent.core import Precedent
from precedent.fake_meko import FakeMeko
from precedent.ledger import Ledger

ADR1 = """# ADR-001: Sessions are stored in Redis

- Status: Superseded by ADR-003

## Context
We needed shared sessions.

## Decision
Store sessions in Redis with a 30 minute TTL.
"""
ADR3 = """# ADR-003: Sessions are signed cookies

- Status: Accepted
- Supersedes ADR-001

## Decision
Sessions are signed cookies; the service keeps no session store. Do not add Redis back.
"""
GUIDE = """# Contributing

Thanks for helping out.

## Style

- Always run the formatter before you push; unformatted code is not reviewed.
- Tests must not call the network. Use the `fake_http` fixture instead of real requests.
- Have fun.

```python
x = must_not_be_picked_up_from_code()
```

Database migrations should never be edited after they have been merged to main.
"""


def _repo(tmp_path):
    (tmp_path / "docs" / "adr").mkdir(parents=True)
    (tmp_path / "docs" / "adr" / "0001-sessions-in-redis.md").write_text(ADR1, encoding="utf-8")
    (tmp_path / "docs" / "adr" / "0003-signed-cookies.md").write_text(ADR3, encoding="utf-8")
    (tmp_path / "CONTRIBUTING.md").write_text(GUIDE, encoding="utf-8")
    (tmp_path / "README.md").write_text("You must read this.\n", encoding="utf-8")
    reviews = tmp_path / "reviews.json"
    reviews.write_text(json.dumps([
        {"id": 7, "path": "app/views.py", "html_url": "https://example.test/pr/1#r7",
         "body": "Nit. Please use `timezone.now()` instead of `datetime.now()`; we always store UTC."},
        {"id": 8, "body": "Looks good to me, thanks!"},
        {"id": 9, "body": "Should this be a list?"}]), encoding="utf-8")
    return tmp_path, reviews


def test_scan_finds_adrs_guide_rules_and_review_rules(tmp_path):
    repo, reviews = _repo(tmp_path)
    found = bootstrap.scan(repo, reviews)
    adrs = [c for c in found if c.kind == "adr"]
    assert [(c.adr_number, c.status) for c in adrs] == [(1, "superseded"), (3, "active")]
    assert adrs[0].superseded_by == 3 and adrs[1].supersedes == [1]
    assert adrs[1].rule.startswith("Sessions are signed cookies")
    guide = [c.rule for c in found if c.kind == "guide"]
    assert len(guide) == 4 and any("formatter" in r for r in guide)
    assert not any("must_not_be_picked_up" in r or "Have fun" in r for r in guide)
    assert all("CONTRIBUTING.md, line" in c.origin for c in found if c.kind == "guide")
    review = [c for c in found if c.kind == "review"]
    assert len(review) == 1 and "timezone.now()" in review[0].rule and "app/views.py" in review[0].origin


def test_apply_links_supersession_so_the_old_adr_is_never_current(tmp_path):
    repo, reviews = _repo(tmp_path)
    p = Precedent(FakeMeko("maintainer"), Ledger(":memory:"))
    out = bootstrap.apply(p, repo, bootstrap.scan(repo, reviews), log=lambda _m: None)
    assert out["decisions"] == 7 and out["supersession_links"] >= 1 and out["documents"] == 3
    rows = {d["title"]: d for d in p.ledger.decisions(("active", "proposed", "superseded"))}
    old = rows["Sessions are stored in Redis"]
    new = rows["Sessions are signed cookies"]
    assert old["status"] == "superseded" and old["superseded_by"] == new["id"]
    assert new["status"] == "active"
    assert sum(1 for d in rows.values() if d["status"] == "proposed") == 5
    brief = p.brief("Where should the login handler keep the session?")
    assert old["id"] not in brief.decision_ids


def test_cli_bootstrap_is_a_dry_run_unless_asked(tmp_path, monkeypatch, capsys):
    repo, reviews = _repo(tmp_path)
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    assert cli.main(["--offline", "bootstrap", str(repo), "--reviews", str(reviews)]) == 0
    out = capsys.readouterr().out
    assert "7 candidate decisions" in out and "nothing written" in out
    assert cli.main(["--offline", "bootstrap", str(repo), "--reviews", str(reviews), "--apply"]) == 0
    assert "recorded 7 decisions" in capsys.readouterr().out
