# Precedent

<!-- measured:start -->
When a team reverses a rule, its coding agents keep following the old one from rules files that never got the change, often in another repository. Precedent is a shared memory of team decisions, built on [Meko](https://mekodata.ai): every agent is briefed on the rule now in force, and a change written to the old rule is blocked in review, naming the decision.

With Aider on a free model and the rule reversed in another repository, agents working from their own repository's rules files shipped the old rule in **8 of 9** tickets, and with Precedent in **1 of 9** (Experiment 7b). 7b was registered before it ran and became the lead after its result was known, when Experiment 7's primary arm was withdrawn (6 December). Its first run (Experiment 7's Aider part, not completed): 7 of 8 against 5 of 8. In one repository, a rules file updated at once did **as well as Precedent: 1 of 8 against 1 of 8** (Experiment 6b).
<!-- measured:end -->

<a href="docs/METRICS.md"><img src="docs/headline.svg" width="720" alt="Bar chart, changes written to the old rule, Aider on one free model throughout. Across repositories, with the repository's own rules files in sync with each other but stale: eight of nine in the registered rerun, one of nine with Precedent; the first run, not completed: seven of eight against five of eight. In one repository, the same-day control: a rules file updated at once, one of eight, the same as Precedent."></a>

<!-- numbers:start -->
**For judges:** one link and one number per criterion.

| Criterion (weight) | Open | The number |
|---|---|---|
| Use of Meko (30%) | [One datapack for every agent](docs/MEKO_USAGE.md) | self-learning 0.21 to 0.83 on a replayed search (one replayed query; includes the newly added decision) |
| Impact and usefulness (25%) | [PR #6](https://github.com/kaushik-srinivasan/precedent/pull/6) | same commit: green, then red 158 seconds later, after the rule changed on main; no new commit |
| Technical execution (20%) | [a real merged change](https://github.com/backstage/backstage/pull/34294) | Backstage #34294 (merged): an offline replay of the review blocks it; a rules file frozen before the reversal flags nothing |
| Innovation (15%) | [Meko owns the supersession record](docs/ARCHITECTURE.md) | 25 of 25 superseded hits read from Meko's own record, 0 from the ledger fallback (Experiment 7b) |
| Presentation (10%) | [Video script](VIDEO_SCRIPT.md) | a 222-second cut in 12 scenes |

**Try it, no key:** `pip install -e .`, then `precedent replay --case backstage` (no Meko call), or open the
[replay page](https://kaushik-srinivasan.github.io/precedent/replay.html). A live re-run needs your own Meko key: the project's free Meko allowance is nearly used up. The replay, the offline demo and the tests need no key and make no Meko call.

**Limits:** [small samples, said plainly](docs/CAVEATS.md#small-samples-plainly) · [every limit](docs/DETAILS.md#honest-limits) · [deviations from the registration](docs/DETAILS.md#deviations-from-the-registration) (Experiment 6 withdrawn, re-run as Experiment 6b)
<!-- numbers:end -->

One scripted take, not a rate, live at real speed (waiting trimmed): a fresh agent without the brief wrote the old, reversed rule; `precedent review --strict` blocked it, citing S02 from Meko, for one Meko conversation turn.

**More ways to run it.** [Offline demo](docs/DETAILS.md#try-it-in-one-minute-no-account) (`precedent --offline seed demo/standards`) · [your own repository](docs/DETAILS.md#60-seconds-on-your-own-repository) · live on a [Meko datapack](docs/DETAILS.md#run-it-on-meko-about-five-minutes) (Meko's name for one team's store): `python -m demo.live` ([a run, 7 December](https://github.com/kaushik-srinivasan/precedent/actions/runs/47901142879)).

**Built on Meko (aiming for the Best use of shared memory award).** **Meko owns the record:** a reversal is stored in Meko as a supersession record and read back from Meko first ([which older ones](docs/DETAILS.md#meko-owns-the-supersession-record)); the decision ledger whose checks decide a block is in Meko AMP Postgres (cluster `precedent-ledger`; SQLite in CI). [Architecture](docs/ARCHITECTURE.md) · [the brain diagram](docs/meko-brain.svg) · [what calls Meko](docs/DETAILS.md#what-calls-meko-and-what-does-not).

[Replay a recorded review, no key](https://kaushik-srinivasan.github.io/precedent/replay.html) (`python -m demo.replay`) · [try a ticket](https://kaushik-srinivasan.github.io/precedent/) · [recall receipt](https://kaushik-srinivasan.github.io/precedent/recall.html) · [a live run](https://github.com/kaushik-srinivasan/precedent/actions/runs/47901142879) · [video script](VIDEO_SCRIPT.md) · [details, how to run it live, honest limits](docs/DETAILS.md) · Apache-2.0 · [ContextCon](https://www.hackerearth.com/lp/challenges/contextcon), theme: Coding agents and ADLC
