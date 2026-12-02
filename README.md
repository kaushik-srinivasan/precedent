# Precedent

**When your team reverses a rule, the work already under way finds out.** **Not just rules sync:** a synced file reaches only the next session. Precedent, a shared team memory on [Meko](https://mekodata.ai), reaches agent sessions already mid-task and pull requests already open: [PR #6](https://github.com/kaushik-srinivasan/precedent/pull/6) turned red with no new commit, in a [live two-tool recording](VIDEO_SCRIPT.md) one tool's reversal fails the other's unchanged file, and the [recall receipt](https://kaushik-srinivasan.github.io/precedent/recall.html) names who was told.

<a href="https://github.com/kaushik-srinivasan/precedent/pull/3"><img src="docs/precedent.gif" width="540" alt="Pull request #3: the review check fails on code written to a reversed rule, passes after the fix, and the pull request is merged"></a>

<!-- measured:start -->
| Result | Without Precedent | With Precedent |
|---|---|---|
| A rule is reversed mid-task (second run, notice delivered by Claude Code's own prompt hook): sessions that shipped the old rule | 14 of 15 after reading, 11 by pattern (rules file) | **0 of 15** (recall notice) |
| Baseline, no reversal | against a complete, up-to-date rules file: 0 of 145 in both arms (a tie) | — |
| A real merged change, [Backstage #34294](https://github.com/backstage/backstage/pull/34294), written to a rule reversed 627 full days earlier | 0 lines flagged (rules file frozen before the reversal) | **blocked**, 1 new line ([replay it, no key](https://kaushik-srinivasan.github.io/precedent/replay.html)) |
| Four tools, four rules files: tickets written to a reversed rule | 45 of 60; 37 of 60 | **0 of 15**; **1 of 15** |

Row 1 has an exploratory replication with Aider on a Gemini model, 8 sessions per arm: the old rule shipped in 7 of 8 with a rules file, 0 of 8 with the recall notice ([Experiment 5b](docs/METRICS.md)). Row 3: one case · [method](docs/METRICS.md) · [every caveat](docs/DETAILS.md#honest-limits)
<!-- measured:end -->

| Judging criterion | Where to look |
|---|---|
| Use of Meko (30%) | [One datapack for every agent](docs/MEKO_USAGE.md): knowledge base, memory, collective memory, traced conversations, artifacts, self-learning; the ledger in its Postgres (SQLite in CI) |
| Impact (25%) | [PR #3](https://github.com/kaushik-srinivasan/precedent/pull/3) blocked, fixed, merged; [PR #6](https://github.com/kaushik-srinivasan/precedent/pull/6) turned red by a reversal with no new commit |
| Technical execution (20%) | 193 offline tests, GitHub Action, [five pre-registered experiments](docs/METRICS.md), nulls reported |
| Innovation (15%) | A [decision ledger](docs/ARCHITECTURE.md) beside vector memory: what replaced what, recall on reversal, appeals |
| Presentation (10%) | [Replay, no key](https://kaushik-srinivasan.github.io/precedent/replay.html), [guided demo](https://kaushik-srinivasan.github.io/precedent/), [trace page](https://kaushik-srinivasan.github.io/precedent/trace.html), [dashboard](https://kaushik-srinivasan.github.io/precedent/dashboard.html), [video script](VIDEO_SCRIPT.md) |

**Award: Best use of shared memory.** One Meko datapack serves every agent; Meko's collective memory is the human gate from "an agent learned it" to team rule. **Meko owns the record:** every reversal is stored in Meko as a supersession record and read back from Meko when a brief or a review meets the old rule; the ledger is the [index](docs/DETAILS.md#meko-owns-the-supersession-record).

[Replay a recorded review, no key](https://kaushik-srinivasan.github.io/precedent/replay.html) (`python -m demo.replay`) · [try a ticket](https://kaushik-srinivasan.github.io/precedent/) · [recall receipt](https://kaushik-srinivasan.github.io/precedent/recall.html) · [a live run](https://github.com/kaushik-srinivasan/precedent/actions/runs/46483511652) · [details, how to run it live, honest limits](docs/DETAILS.md) · Apache-2.0 · built with AI coding tools, as the hackathon allows · [ContextCon](https://www.hackerearth.com/lp/challenges/contextcon), Theme 1
