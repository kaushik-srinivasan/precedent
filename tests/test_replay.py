"""The no-key replay: the CLI cases and the page generator, with the network shut."""
import json
import re
import socket

import pytest

from bench import replaypage
from precedent import cli, replay


@pytest.fixture(autouse=True)
def no_key_no_network(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("the replay must not open a network connection")

    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket.socket, "connect", refuse)
    for name in ("MEKO_API_KEY", "MEKO_DATAPACK_ID", "PRECEDENT_ENV", "AMP_HOST", "AMP_PASSWORD"):
        monkeypatch.delenv(name, raising=False)


def test_backstage_case_blocks_on_the_decision_that_replaced_the_old_rule(capsys, tmp_path,
                                                                          monkeypatch):
    monkeypatch.chdir(tmp_path)     # no .env, no .precedent state
    assert cli.main(["replay", "--case", "backstage"]) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[0] == replay.LABEL and "REPLAY" in replay.LABEL
    assert "python -m demo.live" in out.splitlines()[1]
    for words in ("Verdict   BLOCK", "Decision  ADR014", "(it replaced ADR013)",
                  "KubernetesWatcher.ts:27    import fetch from 'node-fetch';",
                  "Why       Backstage ADR in docs/architecture-decisions/adr014-use-fetch.md",
                  "ADR013 -> ADR014 read from the supersession record in Meko",
                  "this replay matches", "https://github.com/backstage/backstage/pull/34294",
                  "adr013-use-node-fetch.md", "# Recall: ADR013 was reversed by ADR014",
                  "== Trail ==", "not a new use"):
        assert words in out, words
    assert not list(tmp_path.iterdir())     # nothing written to disk


def test_keys_case_blocks_the_stale_change_and_passes_the_fixed_one():
    out = replay.run("keys")
    by = {r["ref"]: r for r in out["reviews"]}
    stale, fixed = by["keys-rules-file"], by["keys-precedent"]
    assert stale["verdict"] == "block" and fixed["verdict"] == "pass"
    assert [(f["decision_id"], f["file"], f["line"]) for f in stale["findings"]] == [
        ("K02", "ledgerline/keys.py", 10)]
    assert stale["matches_recorded"] and fixed["matches_recorded"]
    assert stale["resolution"][0]["path"] == "meko"
    assert out["recall"]["counts"]["change"] == 1
    text = replay.render(out)
    assert "Replaces     K01" in text and "sha256" in text and "Security review" in text


def test_statements_case_says_why_it_is_skipped(capsys):
    assert replay.main(["--case", "statements"]) == 0
    out = capsys.readouterr().out
    assert out.startswith(replay.LABEL) and "SKIPPED:" in out and "S01" in out and "S02" in out
    assert "Verdict" not in out


def test_a_replay_that_differs_from_the_recording_fails(tmp_path, monkeypatch, capsys):
    fx = replay.load("keys")
    fx["changes"][0]["recorded"]["verdict"] = "pass"
    (tmp_path / "keys.json").write_text(json.dumps(fx), encoding="utf-8")
    monkeypatch.setenv("PRECEDENT_REPLAY_DIR", str(tmp_path))
    assert replay.main(["--case", "keys"]) == 1
    assert "THIS REPLAY DIFFERS" in capsys.readouterr().out


def test_fixtures_ship_only_the_added_lines_and_name_their_sources():
    fx = replay.load("backstage")
    ch = fx["changes"][0]
    assert "files" not in ch and sum(len(v) for v in ch["lines"].values()) <= 6
    assert {d["id"]: d["superseded_by"] for d in fx["decisions"]} == {"ADR013": "ADR014",
                                                                     "ADR014": None}
    assert all(s["url"].startswith("https://github.com/backstage/backstage/") for s in fx["sources"])
    assert fx["meko"]["memories"] and fx["meko"]["chunks"]


def test_page_embeds_what_the_code_prints_and_loads_nothing():
    page = replaypage.render()
    assert replaypage.LABEL in page and page.index(replaypage.LABEL) < page.index("<h1>")
    assert "<script" not in page.lower() and "<link" not in page.lower()
    assert not re.search(r"""(?i)\b(src|srcset)\s*=|url\(|@import|<iframe|<form""", page)
    assert "One line:" in page and re.search(r"The result:</b> [^<]*?\d+ of \d+ tickets", page)
    # the page says which parts call Meko, and the one block of real Meko-run output is labelled as recorded
    assert "No Meko call on this page." in page and "What does use Meko." in page and replaypage.LIVE_RUN in page
    live = replaypage.recorded_live("keys")
    assert replaypage.recorded_live("backstage") is None and "Recorded from Meko on " + live["day"] in page
    assert live["text"].startswith("# K02 ") and "cloud.mekodata.ai" in live["text"]
    assert page.count("Run the review</label>") == 2
    for href in ('href="./"', 'href="trace.html"', 'href="explain.html"', 'href="recall.html"',
                 'href="dashboard.html"', "python -m demo.live"):
        assert href in page, href
    for case in ("backstage", "keys"):
        assert replaypage.embedded_output(page, case) == replay.render(replay.run(case))
    assert "NOT REPLAYED" in page
    assert replaypage.render() == page      # the same bytes on every build


def test_other_pages_link_to_the_replay():
    for name in ("bench/demo.template.html", "bench/trace.template.html",
                 "bench/recall.template.html", "docs/index.html", "docs/trace.html",
                 "docs/recall.html", "docs/explain.html"):
        assert 'href="replay.html"' in (replaypage.ROOT / name).read_text("utf-8"), name
    assert (replaypage.ROOT / "docs" / "replay.html").read_text("utf-8") == replaypage.render()
