# Precedent

**Precedent is a shared memory of team decisions for teams that run AI coding agents: when a rule is reversed, agents are briefed on the new one and a change written to the old one is blocked in review.** Built on [Meko](https://mekodata.ai).

<a href="docs/METRICS.md"><img src="docs/headline.svg" width="720" alt="Bar chart: changes written to the old rule after the rule was reversed in another repository. Claude Code: eight of nine with the repository's own rules files, in sync with each other but stale; none of nine with Precedent. Aider: eight of nine against one of nine. Nine tickets per arm; Aider's first run, not completed, is in the limits."></a>

<!-- measured:start -->
**Across repositories** (Experiments 7 and 7b, pre-registered). A rule was reversed in one repository, and the work was in another: with that repository's own rules files, in sync with each other but stale, 8 of 9 files followed the old rule; with Precedent, 0 of 9 (Claude Code). Second vendor's tool, rerun in random order (Aider on a Gemini model, 9 tickets per arm): 8 of 9 against 1 of 9; its first run, not completed, gave 7 of 8 against 5 of 8. ([method](docs/METRICS.md) · [other numbers](docs/DETAILS.md#the-other-numbers))
<!-- measured:end -->

**Try it, no key:** `pip install -e .`, then `precedent replay --case backstage` (no Meko call). Or the [replay page](https://kaushik-srinivasan.github.io/precedent/replay.html).

<!-- numbers:start -->
**[Limits](docs/DETAILS.md#honest-limits):** small samples; in one repository a hook re-reading a rules file that was kept in sync does as well.

| Judging criterion | Where to look |
|---|---|
| Use of Meko (30%) | [One datapack for every agent](docs/MEKO_USAGE.md): knowledge base, memory, collective memory, traced conversations, artifacts, self-learning (0.21 to 0.83 on a replayed search), the ledger in its Postgres ([diagram](docs/meko-brain.svg)) |
| Impact and usefulness (25%) | [PR #6](https://github.com/kaushik-srinivasan/precedent/pull/6) went from green to red with no new commit ([red status run](https://github.com/kaushik-srinivasan/precedent/actions/runs/46522493028) · [checks](https://github.com/kaushik-srinivasan/precedent/pull/6/checks) · [evidence](bench/results/pr6-evidence.json); red check runs: [PR #7](https://github.com/kaushik-srinivasan/precedent/pull/7/checks)). A real merged change, [Backstage #34294](https://github.com/backstage/backstage/pull/34294), is blocked ([replay, no key](https://kaushik-srinivasan.github.io/precedent/replay.html)) |
| Technical execution (20%) | Aider and Claude Code on one Meko memory: the file Aider wrote, untouched, is blocked by Claude Code's reversal ([transcript](demo/transcripts/two_tools_live.json) · [Experiment 5b](docs/DETAILS.md#the-other-numbers), exploratory); offline tests, [registered experiments](docs/PREREG.md) |
| Innovation (15%) | A [decision ledger](docs/ARCHITECTURE.md) beside vector memory: what replaced what, recalls, [who was told](docs/DETAILS.md#what-the-data-shows-precedent-on-meko-adds) |
| Presentation (10%) | [Replay, no key](https://kaushik-srinivasan.github.io/precedent/replay.html) · [guided demo](https://kaushik-srinivasan.github.io/precedent/) · [trace page](https://kaushik-srinivasan.github.io/precedent/trace.html) · [video script](VIDEO_SCRIPT.md) · [live frame](docs/two-tools-block.jpg) |
<!-- numbers:end -->

**Already sync a rules file?** Keep it: [what that covers, what it did not in our runs, and what we did not test](docs/DETAILS.md#works-with-a-shared-rules-repository-covers-what-it-cannot).

**More ways to run it.** [Offline demo](docs/DETAILS.md#try-it-in-one-minute-no-account) (`precedent --offline seed demo/standards`) · [your own repository](docs/DETAILS.md#60-seconds-on-your-own-repository) · live on a [Meko datapack](docs/DETAILS.md#run-it-on-meko-about-five-minutes) (Meko's name for one team's store): `python -m demo.live` ([latest public run](https://github.com/kaushik-srinivasan/precedent/actions/runs/46483511652)).

**Built on Meko (award: best use of shared memory).** **Meko owns the record:** a reversal is stored in Meko as a supersession record and read back from Meko first ([which older ones](docs/DETAILS.md#meko-owns-the-supersession-record)); the decision ledger whose checks decide a block is in the datapack's own Postgres (SQLite in CI). [Architecture](docs/ARCHITECTURE.md) · [what calls Meko](docs/DETAILS.md#what-calls-meko-and-what-does-not).

[Replay a recorded review, no key](https://kaushik-srinivasan.github.io/precedent/replay.html) (`python -m demo.replay`) · [try a ticket](https://kaushik-srinivasan.github.io/precedent/) · [recall receipt](https://kaushik-srinivasan.github.io/precedent/recall.html) · [a live run](https://github.com/kaushik-srinivasan/precedent/actions/runs/46483511652) · [video script](VIDEO_SCRIPT.md) · [details, how to run it live, honest limits](docs/DETAILS.md) · Apache-2.0 · built with AI coding tools, as the hackathon allows · [ContextCon](https://www.hackerearth.com/lp/challenges/contextcon), theme: Coding agents and ADLC
