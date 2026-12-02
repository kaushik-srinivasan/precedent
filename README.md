# Precedent

**Precedent is a shared memory of team decisions for AI coding agents, built on [Meko](https://mekodata.ai).** When your team reverses a rule, Precedent tells the agents that are already mid-task and re-checks the pull requests that are already open, so the old rule does not ship.

<!-- measured:start -->
**The one result.** A team rule was reversed while agents were in the middle of a task. With rules files, agents already mid-task shipped the old rule in 14 of 15 sessions; with Precedent's recall, 0 of 15. An exploratory repeat with a second vendor's agent gave 7 of 8 against 0 of 8. (Experiment 5, pre-registered, second run, notice delivered by Claude Code's own prompt hook: [method](docs/METRICS.md), [every caveat](docs/DETAILS.md#honest-limits).)
<!-- measured:end -->

**Try it in three steps**

1. **Nothing to install:** open the [replay page](https://kaushik-srinivasan.github.io/precedent/replay.html), or run `precedent replay --case backstage` (no key, no network).
2. **One minute, offline:** `pip install -e .`, then the [offline demo](docs/DETAILS.md#try-it-in-one-minute-no-account), starting with `precedent --offline seed demo/standards`.
3. **Live on Meko:** [connect a Meko datapack](docs/DETAILS.md#run-it-on-meko-about-five-minutes) and run `python -m demo.live`.

<a href="https://github.com/kaushik-srinivasan/precedent/pull/3"><img src="docs/precedent.gif" width="540" alt="Pull request #3: the review check fails on code written to a reversed rule, passes after the fix, and the pull request is merged"></a>

<!-- numbers:start -->
**On a real pull request.** [PR #6](https://github.com/kaushik-srinivasan/precedent/pull/6): same commit, green at 21:57 UTC, red at 22:00 UTC after the rule changed on main, with no new commit ([the run that posted the red status](https://github.com/kaushik-srinivasan/precedent/actions/runs/46522493028) · [checks tab](https://github.com/kaushik-srinivasan/precedent/pull/6/checks) · [evidence](bench/results/pr6-evidence.json)). Blocked with red checks: [PR #7](https://github.com/kaushik-srinivasan/precedent/pull/7/checks) ([evidence](bench/results/pr7-evidence.json)).

**The numbers, with their labels.** Second run, notice delivered by Claude Code's own prompt hook: 14 of 15 after reading, 11 of 15 by pattern, against 0 of 15. An exploratory replication with Aider on a Gemini model, 8 sessions per arm: the old rule shipped in 7 of 8 with a rules file, 0 of 8 with the recall notice. With no reversal, against a complete, up-to-date rules file: 0 of 145 in both arms (a tie). [Backstage #34294](https://github.com/backstage/backstage/pull/34294), a real merged change written to a rule reversed 627 full days earlier: blocked, 1 new line; a rules file frozen before the reversal: 0 lines flagged. Tables, drift, judging criteria: [docs/DETAILS.md](docs/DETAILS.md).
<!-- numbers:end -->

**Built on Meko (award: best use of shared memory).** One Meko datapack serves every agent ([how each part of Meko is used](docs/MEKO_USAGE.md), [architecture](docs/ARCHITECTURE.md)). **Meko owns the record:** every reversal is stored in Meko as a supersession record and read back from Meko; the ledger is its [index](docs/DETAILS.md#meko-owns-the-supersession-record), in Meko's Postgres (SQLite in CI). 199 offline tests.

[Replay a recorded review, no key](https://kaushik-srinivasan.github.io/precedent/replay.html) (`python -m demo.replay`) · [try a ticket](https://kaushik-srinivasan.github.io/precedent/) · [recall receipt](https://kaushik-srinivasan.github.io/precedent/recall.html) · [a live run](https://github.com/kaushik-srinivasan/precedent/actions/runs/46483511652) · [video script](VIDEO_SCRIPT.md) · [details, how to run it live, honest limits](docs/DETAILS.md) · Apache-2.0 · built with AI coding tools, as the hackathon allows · [ContextCon](https://www.hackerearth.com/lp/challenges/contextcon), Theme 1
