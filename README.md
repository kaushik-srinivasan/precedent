# Precedent

**Precedent is a shared memory of team decisions for AI coding agents, built on [Meko](https://mekodata.ai).** When your team reverses a rule, every agent is briefed with the current rule, whichever tool it runs in, and the pull requests that are already open are checked again.

<!-- measured:start -->
**Two things a synced rules file does not do.**

1. **A green pull request turned red with no new commit.** [PR #6](https://github.com/kaushik-srinivasan/precedent/pull/6): the same commit went from green to red after the rule changed on main ([red status run](https://github.com/kaushik-srinivasan/precedent/actions/runs/46522493028) · [checks](https://github.com/kaushik-srinivasan/precedent/pull/6/checks) · [evidence](bench/results/pr6-evidence.json)). Red check runs: [PR #7](https://github.com/kaushik-srinivasan/precedent/pull/7/checks) ([evidence](bench/results/pr7-evidence.json)).
2. **A block across two vendors' tools.** Aider and Claude Code on one Meko memory: Claude Code records a reversal, and the file Aider wrote, untouched, is blocked ([live recording, its transcript](demo/transcripts/two_tools_live.json) · [Experiment 5b](docs/DETAILS.md#the-other-numbers), exploratory).

**The one number.** It works when the tools' rules files are not in sync. Four coding tools, four rules files, each reversal written into one of them: agents followed a reversed rule in 37 of 60 tickets; with a Precedent brief, 1 of 15. (Experiment 4, pre-registered, second pass of 75 independent runs: [method](docs/METRICS.md) · [every other number and every caveat](docs/DETAILS.md#the-other-numbers).)

[Limits: what a simple hook also does](docs/DETAILS.md#limits-what-a-simple-hook-also-does): for an agent already mid-task, a hook that re-reads a synced rules file does this too: 0 of 15 sessions shipped the old rule (Experiment 6, our own control).
<!-- measured:end -->

**What else it adds** ([evidence](docs/DETAILS.md#what-the-data-shows-precedent-on-meko-adds)): no hook written per tool; a record of which sessions were told; a trace of every brief and review; a person's approval before a rule spreads.

**Try it in three steps**

1. **Nothing to install, no Meko call:** the [replay page](https://kaushik-srinivasan.github.io/precedent/replay.html), or `precedent replay --case backstage` (no key, no network).
2. **One minute, offline:** `pip install -e .`, then the [offline demo](docs/DETAILS.md#try-it-in-one-minute-no-account) (`precedent --offline seed demo/standards`), or [your own repository](docs/DETAILS.md#60-seconds-on-your-own-repository).
3. **Live on Meko:** [connect a Meko datapack](docs/DETAILS.md#run-it-on-meko-about-five-minutes) run `python -m demo.live` ([latest public run](https://github.com/kaushik-srinivasan/precedent/actions/runs/46483511652)).

<a href="https://github.com/kaushik-srinivasan/precedent/pull/3"><img src="docs/precedent.gif" width="540" alt="Pull request #3: the review check fails on code written to a reversed rule, passes after the fix, and the pull request is merged"></a>

**Built on Meko (award: best use of shared memory).** One Meko datapack serves every agent ([usage](docs/MEKO_USAGE.md), [architecture](docs/ARCHITECTURE.md), [diagram](docs/meko-brain.svg)). **Meko owns the record:** every reversal is stored in Meko as a supersession record and read back from Meko first; the [decision ledger](docs/DETAILS.md#meko-owns-the-supersession-record) whose checks decide a block is in the datapack's own Postgres (SQLite in CI). [What calls Meko and what does not](docs/DETAILS.md#what-calls-meko-and-what-does-not).

[Replay a recorded review, no key](https://kaushik-srinivasan.github.io/precedent/replay.html) (`python -m demo.replay`) · [try a ticket](https://kaushik-srinivasan.github.io/precedent/) · [recall receipt](https://kaushik-srinivasan.github.io/precedent/recall.html) · [a live run](https://github.com/kaushik-srinivasan/precedent/actions/runs/46483511652) · [video script](VIDEO_SCRIPT.md) · [details, how to run it live, honest limits](docs/DETAILS.md) · Apache-2.0 · built with AI coding tools, as the hackathon allows · [ContextCon](https://www.hackerearth.com/lp/challenges/contextcon), theme: Coding agents and ADLC
