# Precedent

**Precedent is a shared memory of team decisions for teams that run coding agents: when a rule is reversed, agents are briefed on the new one and a change written to the old one is blocked in review.** Built on [Meko](https://mekodata.ai).

<a href="docs/METRICS.md"><img src="docs/headline.svg" width="720" alt="Bar chart: changes written to the old rule after the rule was reversed in another repository. Aider, in the registered rerun: eight of nine with the repository's own rules files, in sync with each other but stale; one of nine with Precedent. Nine tickets per arm; Aider's first run, not completed, is beside it."></a>

<!-- measured:start -->
> **Rules files not updated with the reversal: 8 of 9 tickets shipped the old rule; with Precedent, 0 of 9** (Experiment 8A, pre-registered: OpenCode on a free model, across repositories; Fisher exact p = 0.0004).
>
> **A rules file updated at once: 1 of 8 sessions shipped the old rule; with Precedent, 1 of 8 (no difference)** (Experiment 6b, pre-registered: Aider on a free model, sessions in flight, one repository).
>
> Precedent's edge is over rules files that didn't receive the change (e.g. another repository), not over a file updated at once (Experiment 6b: 1 of 8 vs 1 of 8; not updated: 7 of 8).
>
> Beside it, as registered: Experiment 7b, 8 of 9 against 1 of 9 (p = 0.0034); Experiment 7's first Aider run, not completed, 7 of 8 against 5 of 8 (p = 0.57). Experiment 8B paused under the stop rule, one resume scheduled, not completed.
<!-- measured:end -->

**Try it, no key:** `pip install -e .`, then `precedent replay --case backstage` (no Meko call). Or the [replay page](https://kaushik-srinivasan.github.io/precedent/replay.html).

<!-- numbers:start -->
**[Limits](docs/DETAILS.md#honest-limits):** small samples; a rules file updated at once did as well as Precedent (Experiment 6b, above).

**For judges:** one link and one number per criterion.

| Criterion (weight) | Open | The number |
|---|---|---|
| Use of Meko (30%) | [One datapack for every agent](docs/MEKO_USAGE.md) | self-learning 0.21 to 0.83 on a replayed search |
| Impact and usefulness (25%) | [PR #6](https://github.com/kaushik-srinivasan/precedent/pull/6) | same commit: green, then red 158 seconds later, after the rule changed on main; no new commit |
| Technical execution (20%) | [a real merged change](https://github.com/backstage/backstage/pull/34294) | Backstage #34294, blocked in review, with the reason |
| Innovation (15%) | [Meko owns the supersession record](docs/ARCHITECTURE.md) | 32 of 32 superseded hits read from Meko's own record, 0 from the ledger fallback (Experiment 8A) |
| Presentation (10%) | [Video script](VIDEO_SCRIPT.md) | a 154-second cut in 7 scenes |
<!-- numbers:end -->

**More ways to run it.** [Offline demo](docs/DETAILS.md#try-it-in-one-minute-no-account) (`precedent --offline seed demo/standards`) · [your own repository](docs/DETAILS.md#60-seconds-on-your-own-repository) · live on a [Meko datapack](docs/DETAILS.md#run-it-on-meko-about-five-minutes) (Meko's name for one team's store): `python -m demo.live` ([latest public run](https://github.com/kaushik-srinivasan/precedent/actions/runs/46483511652)).

**Built on Meko (award: best use of shared memory).** **Meko owns the record:** a reversal is stored in Meko as a supersession record and read back from Meko first ([which older ones](docs/DETAILS.md#meko-owns-the-supersession-record)); the decision ledger whose checks decide a block is in the datapack's own Postgres (SQLite in CI). [Architecture](docs/ARCHITECTURE.md) · [the brain diagram](docs/meko-brain.svg) · [what calls Meko](docs/DETAILS.md#what-calls-meko-and-what-does-not).

Experiment 6 withdrawn; re-run as Experiment 6b (pre-registered addendum 5ee5449) — details in [docs/CAVEATS.md](docs/CAVEATS.md).

[Replay a recorded review, no key](https://kaushik-srinivasan.github.io/precedent/replay.html) (`python -m demo.replay`) · [try a ticket](https://kaushik-srinivasan.github.io/precedent/) · [recall receipt](https://kaushik-srinivasan.github.io/precedent/recall.html) · [a live run](https://github.com/kaushik-srinivasan/precedent/actions/runs/46483511652) · [video script](VIDEO_SCRIPT.md) · [details, how to run it live, honest limits](docs/DETAILS.md) · Apache-2.0 · [ContextCon](https://www.hackerearth.com/lp/challenges/contextcon), theme: Coding agents and ADLC
