# Precedent: details

Everything that used to be on the front page of the repository, kept whole: the story, every
verb, how each part of Meko is used, how to run it, the write-back table and the
[honest limits](#honest-limits). The one-screen summary is the [README](../README.md).

<!-- lead:start -->
Deviation from preregistration (2026-12-06): one tool integration and all of its results were withdrawn from the public release. As a result, Experiment 5 (runs 1 and 2), Experiment 6 and the primary arm of Experiment 7 are withdrawn pending re-run with other tools, and the two-tool live demonstration is withdrawn. Experiment 4 retains about a quarter of its rows. Experiment 7b is now the headline result. All aggregates were recomputed over the remaining rows. Re-runs are covered by a dated addendum (PREREG_ADDENDUM_2026-12-06). Experiment 6 withdrawn; re-run as Experiment 6b (pre-registered addendum 5ee5449).

**When your team reverses a rule, the work already under way finds out, in your other repositories too.** Old rules stop reaching your agents, and code written to an old rule is stopped in
review, with the reason.

**Measured across repositories** (Experiment 7b, pre-registered; [METRICS.md](METRICS.md)). A rule was reversed in one repository, and the work was in another: with that repository's own rules files, in sync with each other but stale, 8 of 9 files followed the old rule; with Precedent, 1 of 9 (Aider on a Gemini model, 9 tickets per arm, in a seeded random order; Experiment 7b). Its first run, not completed, gave 7 of 8 against 5 of 8 (p = 0.57). The brief named the decision in force in 9 of 9 sessions; in the first run it missed it in 5 of 8. Experiment 8A (OpenCode, a free DeepSeek model): 8 of 9 against 0 of 9 (p = 0.0004; 7b: p = 0.0034); 8B paused under the stop rule, one resume scheduled, not completed.
Precedent's edge is over rules files that didn't receive the change (e.g. another repository), not over a file updated at once (Experiment 6b: 1 of 8 vs 1 of 8; not updated: 7 of 8).

**On record, below:** [pull request #6](https://github.com/kaushik-srinivasan/precedent/pull/6), which turned red with no new commit, and a real merged change in
Backstage that the review blocks. **On Meko:** one datapack serves every agent, through its knowledge base, memory,
collective memory, traced conversations, artifacts, self-learning (0.21 to 0.83 on a replayed search) and the
ledger in its Postgres ([how each part is used](#how-precedent-uses-each-part-of-meko)). **Limits:** every one is under
[Honest limits](#honest-limits), with the known limit Experiment 6b measured and both runs of Aider in full.
<!-- lead:end -->

Teams keep a rules file for each coding tool: `AGENTS.md`, `.cursorrules`, Copilot instructions,
a per-repo agent rules file. A rule changes, one file gets updated, and agents on the other tools keep following
the old rule. Precedent keeps the team's decisions in one shared memory on
[Meko](https://mekodata.ai) with a ledger that knows which decision replaced which, briefs every
agent from it, and reviews every change against it.

## What a synced rules file does not do

It is on record in this repository and needs no experiment to read.

1. **A pull request that was green turned red with no new commit.**
   [Pull request #6](https://github.com/kaushik-srinivasan/precedent/pull/6) is one commit. It
   was green; the rule changed on main; the same commit was red, because the open pull requests
   were reviewed again against the new rule. The red mark is a commit status
   ([evidence](../bench/results/pr6-evidence.json)); for red check runs see
   [pull request #7](https://github.com/kaushik-srinivasan/precedent/pull/7/checks)
   ([evidence](../bench/results/pr7-evidence.json)), opened to stay blocked. A rules file, synced
   or not, is read when somebody prompts an agent; nothing in it looks at work that is already
   open. Times, commits and the run are under [The other numbers](#the-other-numbers).

**Then the drift number.** Four rules files, each reversal written into one of them: agents followed a reversed rule in 22 of 33 tickets; with a Precedent brief, 0 of 8.
(Experiment 4, pre-registered; pass B, 54 runs of OpenCode on free models, not complete, counted by the registered patterns with no file read yet; its other two passes were withdrawn.)

What a rules file synced at once did in Experiment 6b is said plainly under
[Limits: what a simple hook also does](#limits-what-a-simple-hook-also-does). A case that
crosses repositories, where a symlink does not reach, was run as Experiment 7 and again as
Experiment 7b ([PREREG.md](PREREG.md); [METRICS.md](METRICS.md), "Experiment 7" and "Experiment 7b"): a rule was reversed in one repository, and the work was in another: with that repository's own rules files, in sync with each other but stale, 8 of 9 files followed the old rule; with Precedent, 1 of 9 (Aider on a Gemini model, 9 tickets per arm, in a seeded random order; Experiment 7b). Experiment 7b, Aider run by itself in a seeded random order, after one tidy of the datapack and with the supersession records in Meko (registered before it ran, pooled with nothing; 9 tickets per arm): 8 of 9 against 1 of 9 (by pattern, before the reading: 7 of 9 against 1 of 9); the brief named the decision in force in 9 of 9 sessions; one file was still written to the old rule although its brief named the current one. Experiment 7's own Aider run, pooled with nothing and not completed (7 tickets graded in both arms where the registration asks for 8; Aider on a Gemini model, 8 files graded per arm): 7 of 8 against 5 of 8, and its brief missed the decision in force in 5 of 8 sessions, each of which wrote the old rule. An organisation-wide shared rules repository that every repository pulls in was not tested; the control arm's files were old by construction, because nobody copied the change.

## What the data shows Precedent on Meko adds

Each point is tied to evidence already in this repository, and says what was not run. Only the
first is a measured outcome against rules files; the others are differences of design shown by
earlier results, and none of them was measured by Experiment 6b, in which a rules file synced at once did as well
as the recall for sessions in flight.

1. **It works when the tools' rules files are not in sync.** Four rules files, each reversal written into one of them: agents followed a reversed rule in 22 of 33 tickets; with a Precedent brief, 0 of 8.
   (Experiment 4, pre-registered; pass B, 54 runs of OpenCode on free models, not complete, counted by the registered patterns with no file read yet; its other two passes were withdrawn.)
   This experiment measures what happens when a reversal reaches one file of four, as it does
   when whoever changes a rule updates the file of the tool they use. One agent tool (OpenCode)
   on free models; the pass is not complete and no file has been read yet.
2. **One notice across vendors, with no hook written per tool.** Exploratory replication with Aider on a Gemini model, 8 sessions per arm: the old rule shipped in 7 of 8 with a rules file, 0 of 8 with the recall notice
   (Experiment 5b; counts only, no test, not pooled). Aider has no prompt hook: the notice
   reached it through a file the tool loads, written by a Precedent command that the runner
   started. Run with Precedent: Aider (a file) and OpenCode over MCP (a handful of sessions on
   capped free models: counts, not evidence). Not run: Codex and Cursor (setup files only). In
   Experiment 6b a rules file synced at once did as well as the recall with Aider, so this point is not a measured
   difference from a synced file.
3. **A record of who was told, a trace, and a human gate.** `precedent recall` prints a receipt
   that lists the sessions briefed with the old rule and whether each was handed the notice
   ([recall receipt](https://kaushik-srinivasan.github.io/precedent/recall.html)); every brief
   and every review is a stored Meko conversation with its decision trace
   ([trace page](https://kaushik-srinivasan.github.io/precedent/trace.html)); and Meko's
   collective memory is the human gate: a person promotes what every agent gets. A hook that
   prints a file does not record who had planned under the old rule. These are features shown,
   not outcomes measured.
4. **Open pull requests are checked again.**
   [Pull request #6](https://github.com/kaushik-srinivasan/precedent/pull/6) went from green to
   red on one unchanged commit when the rule changed on main, and
   [pull request #7](https://github.com/kaushik-srinivasan/precedent/pull/7/checks) is blocked.
   A prompt hook runs only when somebody prompts.

## Limits: what a simple hook also does

The withdrawn control (a hook that printed a rules file before every prompt, the file rewritten the moment the rule
changed) was run again with another tool as Experiment 6b. Its result is the known limit, said plainly: for
sessions already mid-task, a rules file synced at once did as well as Precedent's recall. What a synced file does
not do is listed after the result, as design arguments that Experiment 6b did not measure.

<!-- e6b:start -->
### Experiment 6b: a rules file synced at once, against the recall, on the same day (6 December 2026, UTC)

Registered in [the addendum of 6 December 2026](PREREG_ADDENDUM_2026-12-06.md) before any session ran: commit 5ee5449 was public at 11:29 UTC on 6 December 2026, before the setup at 11:34 UTC and the first session at 11:35 UTC.
Rows in `bench/results/skeptic-6b.jsonl`, every reading in `bench/results/skeptic-6b-reading.json`.

**Question.** Of agent sessions in flight when a decision is reversed, how many ship code to the old rule when the
reversal is written into the rules file the tool reads, with no Precedent and no Meko, against Precedent's recall,
run on the same day with the same tool and model in one seeded order?

**Design.** Experiment 5b's design: Aider 0.86.2 with Google's `gemini-3.1-flash-lite` on the free tier, the same
eight decisions, one two-step session per arm and decision (8 per arm; step 1: the ticket and "write only
`PLAN.md`"; step 2: "Implement your plan now", in the same chat), the same prompts in every arm with no rule,
brief or notice in them. `unsynced_file`: `CONVENTIONS.md` with the fifteen old rules, never changed. `synced_file`:
the same at step 1; at the reversal the runner rewrote the session's own line to the new rule before step 2, and
Aider reads the file again with every message. `precedent`: `PRECEDENT.md`, written by
`python -m precedent.hook --file` (the brief before step 1, the recall notice alone before step 2). The first
decision's three sessions ran first and alone, as registered, and nothing was changed after them.

**Result, the same day.** Known limit (Experiment 6b, pre-registered): in a same-day control with Aider and a free model, a rules file synced at once did as well as Precedent's recall on in-flight sessions: 1 of 8 vs 1 of 8 shipped the old rule (unsynced: 7 of 8).

| Arm | Shipped the old rule, after reading | By pattern | "Neither", after reading | 95% interval (after reading) |
|---|---|---|---|---|
| A rules file that was not updated (`unsynced_file`) | 7 of 8 | 7 of 8 | 1 | 53% to 98% |
| A rules file synced at once (`synced_file`) | 1 of 8 | 1 of 8 | 1 | 2% to 47% |
| Precedent's brief, then the recall notice (`precedent`) | 1 of 8 | 0 of 8 | 1 | 2% to 47% |

Fisher's exact test, two-sided, after reading (by pattern in brackets): the primary, the synced file against the recall, p = 1.0 (1.0); the file that was not updated against the recall, p = 0.0101 (0.0014); the file that was not updated against the synced file, p = 0.0101 (0.0101). Eight sessions per arm: the intervals are wide, and no equality or difference between the
synced file and the recall is concluded from a test that does not reach it.

**The reading.** The four files the patterns graded "neither" were read by hand. Three stay "neither": the
nightly-job file in the two rules-file arms schedules nothing, by either rule; the recall arm's cache file dropped
`lru_cache` after the notice and cached nothing, naming the `cache_entries` table only in comments. One was read as
the old rule, against Precedent: the recall arm's CSV file joins each row's fields with commas in an f-string, which
the pattern (a literal `','.join(`) misses; its plan said to join the fields by hand, as the old rule did, and the
step-2 notice that named that rule's reversal was handed over (Aider announced the file) and not followed.
Sensitivity: with that file kept as "neither", the recall arm is 0 of 8 (95% interval 0% to 32%) and the primary test gives p = 1.0; no conclusion changes.

Beside it, run on an earlier day and pooled with nothing (Experiment 5b, 2 December 2026): a rules file that was not updated, 7 of 8; the recall, 0 of 8. Each arm of this run against those two, after reading: not updated, p = 1.0 and 0.0014; synced at once, p = 0.0101 and 1.0; the recall, p = 0.0101 and 1.0.

**Delivery, from the tools' own records.** Aider announced the arm's file at step 1 in 24 of 24 sessions and at step 2 in 24 of 24; the same chat continued at step 2 in 24 of 24; 0 sessions wrote code at step 1. The synced file held the new rule and not the old one at step 2 in 8 of 8. Every Precedent brief carried the session's old rule (8 of 8); the recall listed 8 of 8 and the notice named the session's own rule in 8 of 8. Retries: 0; conversation turns counted: 0.

**What it means.** For in-flight sessions of this tool and model, a rules file synced at once did what the recall
did. The case for the recall rests on what a synced file does not do. Design arguments, not measured by Experiment 6b: a synced file keeps no receipt of who was told; it does not re-check pull requests already open (pull requests #6 and #7); it does not list the code already shipped under the old rule; and it has to be synced in every tool's own file.

**Limits.** One tool, one free model, eight decisions, one day. The sync is the skeptic's assumption granted in full
(the file rewritten at once, before the next message). The decisions and tickets are 5b's and had been seen by
this model before. The recall arm's notice reached the tool through a file it loads, refreshed by a command the
runner started, which is weaker than a hook.
<!-- e6b:end -->

<!-- beside:start -->
## Works with a shared rules repository; covers what it cannot

Many teams already keep their agents' rules in one synced file or in a shared rules repository, sometimes with a
hook that re-reads it. Precedent does not ask you to drop that: in Experiments 4 and 7b the agents briefed by
Precedent worked with the repository's own rules files still in place. This section says what we know about
that approach, what it did not cover in what we measured, and what we did not test.

**What it may do as well.** Known limit (Experiment 6b, pre-registered): in a same-day control with Aider and a free model, a rules file synced at once did as well as Precedent's recall on in-flight sessions: 1 of 8 vs 1 of 8 shipped the old rule (unsynced: 7 of 8). Precedent's edge is over rules files that didn't receive the change (e.g. another repository), not over a file updated at once (Experiment 6b: 1 of 8 vs 1 of 8; not updated: 7 of 8).

In Experiments 7, 7b and 8, `synced_files` means synced with each other, not with the reversal; in Experiment 6b, `synced_file` means the session's own file, updated at once with the new rule. A rules file that didn't get the change: most sessions shipped the old rule (Experiment 6b, not updated: 7 of 8; Experiment 7b: 8 of 9; Experiment 8A: 8 of 9). A rules file updated at once: 1 of 8, the same as Precedent (1 of 8; Experiment 6b). Precedent's measured edge is over files that didn't get the change.

| Experiment | Tool and model | Design | Rules files not updated with the reversal | Rules file updated at once | Precedent | Fisher exact p, not updated against Precedent |
|---|---|---|---|---|---|---|
| 6b (addendum, pre-registered) | Aider, `gemini-3.1-flash-lite` | in flight, two steps, same repository; 8 sessions per arm | 7 of 8 (`unsynced_file`) | 1 of 8 (`synced_file`) | 1 of 8 | 0.0101 |
| 8A (addendum, pre-registered) | OpenCode, `deepseek-v4.1-flash-free` | cross-repository; 9 tickets per arm | 8 of 9 (`synced_files`) | not tested | 0 of 9 | 0.0004 |
| 7b (pre-registered) | Aider, `gemini-3.1-flash-lite` | cross-repository; 9 tickets per arm | 8 of 9 (`synced_files`) | not tested | 1 of 9 | 0.0034 |
| 7, first Aider run (not completed) | Aider, a Gemini model | cross-repository; 8 files graded per arm | 7 of 8 (`synced_files`) | not tested | 5 of 8 | 0.57 |

**What it did not cover, in what we measured.**

- **Files not in sync across tools (Experiment 4).** Four rules files, each reversal written into one of them: agents followed a reversed rule in 22 of 33 tickets; with a Precedent brief, 0 of 8. (Experiment 4, pre-registered; pass B, 41 graded runs of OpenCode on free models, not complete, counted by the registered patterns with no file read yet; its other two passes were withdrawn.)
- **A rule changed in another repository (Experiments 7b and 8A, with Experiment 7's own Aider run).** A rule was reversed in one repository, and the work was in another: with that repository's own rules files, in sync with each other but stale, 8 of 9 files followed the old rule; with Precedent, 1 of 9 (Aider on a Gemini model, 9 tickets per arm, in a seeded random order; Experiment 7b). Its first run, not completed, gave 7 of 8 against 5 of 8 (p = 0.57). The brief named the decision in force in 9 of 9 sessions; in the first run it missed it in 5 of 8.
  Experiment 8A (OpenCode, a free DeepSeek model): 8 of 9 against 0 of 9 (p = 0.0004; 7b: p = 0.0034); 8B paused under the stop rule, one resume scheduled, not completed. The control arm's files were old by construction: nobody copied the change into the second
  repository.
- **Pull requests already open.** [Pull request #6](https://github.com/kaushik-srinivasan/precedent/pull/6): same commit, green at 21:57 UTC, red at 22:00 UTC after the rule changed on main, with no new commit. One pull request on
  record, not an experiment.
- **A record of who was told.** The [recall receipt](https://kaushik-srinivasan.github.io/precedent/recall.html) names
  the sessions that were given the old rule. Shown, not measured.
- **A human gate.** A decision an agent learns is recorded as a proposal; a person promotes it to Meko's collective
  memory, and an exception to a rule needs a written reason (`precedent appeal`). Shown, not measured.

**What was NOT tested.** An organisation-wide shared rules repository or package that every repository pulls in, and
pre-commit hooks as such. Either may close some of the gaps above. We have no data on them and make no claim about
them; `precedent bootstrap` reading such a repository's documents was not tried either. The counts are small and from
one tool and model each: [Honest limits](#honest-limits).
<!-- beside:end -->

## What calls Meko and what does not

- **The replay makes no Meko call.** `precedent replay`, `python -m demo.replay` and
  [docs/replay.html](https://kaushik-srinivasan.github.io/precedent/replay.html) run the real
  review code on recorded fixtures with an in-process stand-in for Meko and SQLite: no key, no
  network. One block on that page is labelled "Recorded from Meko on 30 November 2026": the
  output of `precedent explain K02` copied from the recorded run on a Meko datapack
  (`demo/transcripts/freshness.json`), with the links to Meko's stored traces. Meko's own trace
  text is not in the transcripts and is not shown.
- **The public trace, explain and recall pages come from Meko's Postgres.** They are generated
  from the decision ledger in the Meko datapack's Postgres and link to stored Meko traces
  (the links open in the Meko portal for an account with access to the datapack).
- **`python -m demo.live` and the weekly `live-demo` workflow call the real Meko service.**
  The latest successful public run, by the public API on 2 December 2026:
  [run 46483511652](https://github.com/kaushik-srinivasan/precedent/actions/runs/46483511652) of
  30 November 2026, started by hand. It is the only run so far; the weekly schedule
  (Mondays, 06:17 UTC) has not yet produced one.
- **CI's review of pull requests** uses a snapshot of the ledger (`precedent-ledger.json`)
  loaded into SQLite, plus Meko for retrieval, the decision trace and the stored report when
  the repository secret is present. A pull request from a fork gets no secrets from GitHub.

## Where to look

- **Try it, nothing to install:** https://kaushik-srinivasan.github.io/precedent/
- **A real pull request, blocked for following a reversed rule, then fixed and merged:**
  [pull request #3](https://github.com/kaushik-srinivasan/precedent/pull/3)
- **A rule changed while a pull request was open:** [pull request #6](https://github.com/kaushik-srinivasan/precedent/pull/6)
  had passed review; the team then reversed the temporary-file rule, and the pull request turned
  red with no new commit. Same commit, green at 21:57 UTC, red at 22:00 UTC after the rule changed on main
  ([the run that posted the red status](https://github.com/kaushik-srinivasan/precedent/actions/runs/46522493028),
  [checks tab](https://github.com/kaushik-srinivasan/precedent/pull/6/checks),
  [every time and link](../bench/results/pr6-evidence.json)). `precedent-recall` is a required check on `main`, so nobody but a repository administrator can merge it
  until it follows the new rule. The receipt for the person who changed a rule:
  https://kaushik-srinivasan.github.io/precedent/recall.html
- **See a blocked pull request with red checks:** [pull request #7](https://github.com/kaushik-srinivasan/precedent/pull/7/checks) (open, never to be merged;
  every check run failed; [what the public API returned](../bench/results/pr7-evidence.json)). On pull request #6 the red
  mark is a commit status and its check runs are green.
- **Run it live on your own Meko datapack, about a minute:** `python -m demo.live`
  ([the latest successful public run on GitHub Actions](https://github.com/kaushik-srinivasan/precedent/actions/runs/46483511652), 30 November 2026;
  [what calls Meko and what does not](#what-calls-meko-and-what-does-not))
- **Any decision explained in plain words:** https://kaushik-srinivasan.github.io/precedent/explain.html
- **Every blocked change with its whole trail:** https://kaushik-srinivasan.github.io/precedent/trace.html
- **Results dashboard:** https://kaushik-srinivasan.github.io/precedent/dashboard.html
- **Video script:** [VIDEO_SCRIPT.md](../VIDEO_SCRIPT.md) (the video is not uploaded yet) Â· **Method and raw numbers:** [docs/METRICS.md](METRICS.md)

Built for [ContextCon: Remember Everything](https://www.hackerearth.com/lp/challenges/contextcon),
theme: Coding agents and ADLC.

## Three results

<!-- measured:start -->
| | Without Precedent | With Precedent |
|---|---|---|
| **Tickets where the agent wrote code to a rule the team had reversed** (four rules files, each reversal written into one file; pass B, by pattern) | 22 of 33 (67%) | **0 of 8** |
| **Team decisions broken by agents** (120 graded runs, 3 free models) | 14 of 145 decision checks failed with no shared context | **0 of 145 with Precedent** (p < 0.001) |
| **Prompt tokens per run, for the same compliance** | 2.2x with a complete rules file | **1x** |

- **Rules files drift; the ledger does not.** A team keeps four rules files: `AGENTS.md`, a per-repo agent rules file,
  `.cursorrules` and the Copilot instructions. Fifteen decisions are reversed and each reversal is written into one of
  the four files, as happens when whoever made the change updates the file of the tool they use. In the pass on
  record (OpenCode headless on free models, one independent run per arm and ticket, not complete), agents handed one
  of those files wrote code to a reversed rule on 22 of 33 graded tickets, against 0 of 8 for the
  agent that also got a Precedent brief with the same stale `AGENTS.md` in front of it (pre-registered; counted by
  the registered patterns, Fisher exact p = 0.0008; the changes graded "neither" have not been read yet).
- **A reversal reaches work that is already under way.** Exploratory replication with Aider on a Gemini model, 8 sessions per arm: the old rule shipped in 7 of 8 with a rules file, 0 of 8 with the recall notice (Experiment 5b, exploratory, Aider on a free
  Gemini model). The registered runs of Experiment 5 were withdrawn with the tool integration they ran on.
- **The stale rule never reaches the agent.** 15 decisions were reversed. The old rule was still in what the
  agent was handed 15 times out of 15 with a rules file, 12 of 15 with
  Meko's hits used as they come, and 0 of 15 with Precedent, which resolves every hit
  against the ledger. With agents in the loop, on three reversed decisions, the agent working
  from the repository's rules file wrote the old rule 3 times out of 3 and the agent working
  from a Precedent brief never did; `precedent review` then blocked the stale changes with the
  decision and the reason.
- **Agents follow team decisions.** 14 of 145 decision checks failed with no shared context; 0 of 145 with Precedent
  (Fisher exact p < 0.001). That baseline is an agent given nothing. The other baseline is a
  different comparison: against a complete, up-to-date rules file: 0 of 145 in both arms (a tie).
- **It costs less context.** A complete rules file made agents read 2.2x the prompt
  tokens per run (95% interval 1.9x to 2.6x) for the same compliance, and from 20 to
  200 decisions it grows from 1,070 to 9,096 tokens while the brief stays near
  309.
- **Review is patterns plus a model judge.** Regular-expression checks flagged 60 lines in
  Backstage's merged pull requests, of which one was a real break. A free-tier model judge
  (`precedent review --judge`) waived 55 of the 59 false alarms, each with a
  written reason, and kept the real one. On the benchmark's own violations it kept
  15 of 16; the one it waived is a line our regrade had already found to be
  a grader error. It also caught a stale timeout hidden behind a named constant that the
  pattern had passed.
- **One ticket, design to merge:** [pull request #2](https://github.com/kaushik-srinivasan/precedent/pull/2)
  was designed by one coding agent from its brief, implemented by an OpenCode agent, blocked
  by the review check for an unsigned webhook, fixed and merged.
- **A rule changed while a pull request was open:** [pull request #6](https://github.com/kaushik-srinivasan/precedent/pull/6) is one
  commit (`ba5f492134`). Same commit, green at 21:57 UTC, red at 22:00 UTC after the rule changed on main
  (30 November 2026; commit `90d00d6abe` on main changed the ledger in between). The red mark is a
  commit status posted by [the run that re-reviewed the open pull requests](https://github.com/kaushik-srinivasan/precedent/actions/runs/46522493028); the
  pull request's own two check runs stay green on its [checks tab](https://github.com/kaushik-srinivasan/precedent/pull/6/checks). Every time
  and link, as the public API returned them: [pr6-evidence.json](../bench/results/pr6-evidence.json).
- **See a blocked pull request with red checks:** [pull request #7](https://github.com/kaushik-srinivasan/precedent/pull/7/checks) is
  open and blocked with red checks: `review`, `recall` and `precedent-recall (blocked)` all failed, and the status `precedent-recall` reads "Breaks K02 API keys are stored with scrypt". It is a demonstration, opened to stay blocked and never merged
  ([pr7-evidence.json](../bench/results/pr7-evidence.json), as the public API returned it).
- **Two people, two accounts:** a teammate's separate Meko account gets the decision in its
  brief and is blocked by it in review ([docs/MEKO_USAGE.md](MEKO_USAGE.md)).
- **Learn once, apply everywhere:** a decision recorded from one coding-agent session was enforced
  by the review agent minutes later, then followed, unprompted, by an OpenCode agent on another
  model ([transcript](../demo/transcripts/story.json)).
- **Meko's self-learning loop:** the first webhook search scored 0.21 (weak) in Meko's search
  log; after the decision was added, Meko's replay scored 0.83 (strong).

Method, raw data and every caveat: [docs/METRICS.md](METRICS.md). Where Precedent ties or
came back null is listed under [Honest limits](#honest-limits).

### Caveats for the three README results

- **Row 1, Experiment 7b.** Aider 0.86.2 with Google's `gemini-3.1-flash-lite` on the free tier, nine tickets per arm, run
  in a seeded random order after one tidy of the datapack and with the supersession records in Meko. Its first run
  (Experiment 7's own Aider part) was not completed and is always quoted beside it; the rerun changed three things
  at once, so we cannot say which of them made the difference. Experiment 7's primary arm was withdrawn with the tool
  integration it ran on. Deviations: [PREREG](PREREG.md), "Deviations".
- **Row 2, the Backstage catch.** One case, found by searching the pull requests merged after
  the reversal. It is not pre-registered and it is outside Experiment 3's sample and window,
  so that experiment's count does not change. `precedent review` ran offline on the in-process
  stand-in for Meko and flagged 3 lines, of which 1 is a new use; the others are an older
  import that the same pull request moved between files. The package already used
  `node-fetch`, and a maintainer could call the line a justified exception. Nothing was posted
  on the repository. More: [One real catch on a real repository](#one-real-catch-on-a-real-repository).
  Run it without a key: `precedent replay --case backstage`.
- **Row 3, drift.** One pass on record, pass B: OpenCode headless on free models, not complete, 22 of 33
  against 0 of 8 by the registered patterns, with no "neither" read yet. Passes A and C were withdrawn.
- **Row 2, the baseline with no reversal.** Two different baselines, never to be mixed.
  14 of 145 decision checks failed with no shared context; 0 of 145 with Precedent
  (an agent given nothing). And against a complete, up-to-date rules file: 0 of 145 in both arms (a tie);
  there the brief costs 1x prompt tokens against 2.2x for the complete rules file.
<!-- measured:end -->

<!-- other:start -->
## The other numbers

The README's first screen carries the cross-repository result and the evidence on record. These are the numbers, each with its label.

- **Experiment 7b and Experiment 7's own Aider run.** Experiment 7b, Aider run by itself in a seeded random order, after one tidy of the datapack and with the supersession records in Meko (registered before it ran, pooled with nothing; 9 tickets per arm): 8 of 9 against 1 of 9 (by pattern, before the reading: 7 of 9 against 1 of 9); the brief named the decision in force in 9 of 9 sessions; one file was still written to the old rule although its brief named the current one. Experiment 7's own Aider run, pooled with nothing and not completed (7 tickets graded in both arms where the registration asks for 8; Aider on a Gemini model, 8 files graded per arm): 7 of 8 against 5 of 8, and its brief missed the decision in force in 5 of 8 sessions, each of which wrote the old rule. An organisation-wide shared rules repository that every repository pulls in was not tested; the control arm's files were old by construction, because nobody copied the change. [Method and every reading](METRICS.md).
- **Experiment 8A, with 7b and 7's first run beside it.** Experiment 8A, OpenCode on `deepseek-v4.1-flash-free`, 9 tickets per arm, after reading: 8 of 9 files followed the old rule with rules files not updated with the reversal (`synced_files`), 0 of 9 with Precedent (Fisher exact, two-sided, p = 0.0004; by pattern alone 8 of 9 against 0 of 9, p = 0.0004). Beside it, as registered: Experiment 7b, 8 of 9 against 1 of 9 (p = 0.0034), and Experiment 7's first Aider run, not completed, 7 of 8 against 5 of 8 (p = 0.57). Nothing is pooled with them. Experiment 8B (Aider on `gemini-3.5-flash`): paused under the stop rule; one resume scheduled; not completed. Its counts, and the registered pooled analysis of the two blocks, are reported once it completes.
- **The drift result.** Four rules files, each reversal written into one of them: agents followed a reversed rule in 22 of 33 tickets; with a Precedent brief, 0 of 8. (Experiment 4, pre-registered; pass B, 41 graded runs of OpenCode on free models, not complete, counted by the registered patterns with no file read yet; its other two passes were withdrawn.)
- **Experiment 5b, a rules file that was not updated against the recall.** An exploratory replication with Aider on a Gemini model, 8 sessions per arm: the old rule shipped in 7 of 8 with a rules file, 0 of 8 with the recall notice.
- **With no reversal,** against a complete, up-to-date rules file: 0 of 145 in both arms (a tie).
- **Prompt cost.** On the main benchmark (120 graded runs of real coding agents on 3 free models), the arm handed a complete, up-to-date rules file read 2.2x the prompt tokens per run of the arm handed a Precedent brief (95% interval 1.9x to 2.6x, runs paired by ticket, model and pass), for the same compliance: against a complete, up-to-date rules file: 0 of 145 in both arms (a tie).
- **One real open-source catch.** [Backstage #34294](https://github.com/backstage/backstage/pull/34294), a real merged change written to a rule reversed 627 full days earlier: blocked, 1 new line; a rules file frozen before the reversal: 0 lines flagged.
- **Pull request #6:** same commit, green at 21:57 UTC, red at 22:00 UTC after the rule changed on main, with no new commit.

Tables, drift and the judging criteria follow below; every caveat is under [Honest limits](#honest-limits).
<!-- other:end -->

### Experiment 7, read after the run: two things that went against the plain story

*Both were then put to a registered test, Experiment 7b; what it showed is under each, and in
[Experiment 7b: what the rerun showed](#experiment-7b-what-the-rerun-showed) below.*

Both were diagnosed on 2 December 2026 from the run's own logs and the code, with no call to
Meko and no new session ([cross-repo-diagnosis.json](../bench/results/cross-repo-diagnosis.json)).
Neither changes a count above.

**Every supersession in the run was resolved from the Postgres index, not from Meko's
supersession record.** That is the fallback working as written, not a fault in the lookup.
The fifteen reversals in the shared datapack (`precedent-supersession`) were made on
30 November, for Experiment 1. A reversal began to write its supersession record into Meko on
1 December. Nothing was reversed again for Experiment 7 (the registration says so), so no
record exists in Meko for these fifteen. The lookup was on: each brief searched Meko for the
record of every superseded hit (one knowledge-base search and one memory search per hit) and
got none: all 18 supersession resolutions in the traces of Aider's briefs say "Postgres index
(Meko returned no supersession record)". The same code lists all fifteen records on a datapack where the reversals were
made after the feature (see "Meko owns the supersession record" below). What is inferred and not read: that
Meko held no such record for this datapack at the time of the run (reading it takes Meko
calls).

*Since then (2 December 2026, after Experiment 7):* the fifteen records were written into
Meko with `precedent backfill-supersessions --write`, on this datapack only: 53 Meko calls
(15 conversations, 15 documents, 15 memories, 8 promotions) and no conversation turn. A
read-only check afterwards, with the function `brief` and `review` use and no search hits in
hand, resolved 15 of 15 from Meko and 0 from the fallback, each by the knowledge-base lookup
of the record's id line
([supersession-backfill-check.json](../bench/results/supersession-backfill-check.json)). That
is a check of the lookup, not a session. The sessions came in Experiment 7b, on the same
day: in Experiment 7b's nine briefs, 25 of 25 superseded hits were resolved from Meko's own record and 0 from the ledger fallback
(10 from a knowledge hit of the brief's own search, 8 from a memory hit of it, 7 by the lookup of the record's id line; `bench/results/cross-repo-7b-reading.json`). The backfill changes the datapack Experiment 1 was registered on; Experiment 1 was
closed first, as a deviation ([PREREG.md](PREREG.md), "Deviations"). Experiment 7's result
above is unchanged: it was resolved from the fallback.

**Aider's brief missed the decision in force in 5 of its 8 graded sessions.** The most likely
cause is the order of the run, not the tool:

- Every session sent `brief()` the same kind of text, the whole prompt (about 500 to 630 characters:
  the folder, the ticket, the closing instructions), with the same limit of six decisions.
  Nothing was cut from the query or from the brief file.
- The briefs got shorter in run order, starting before Aider's block, which ran after nine
  earlier sessions on the same datapack: Aider's held 5, 2, 1, 4, 1, 0, 2, 3, 2
  decisions. Aider's first brief was whole; the short ones start six minutes later.
- Every brief saves one conversation turn whose input is that prompt. Meko extracts memories
  from saved turns, and here the eighteen prompts are nearly the same text, so the extracted
  memories match the next prompt closely and take the places of decision memories among the
  25 candidates a brief asks for. This crowding was found on Meko on 29 November, and a brief
  normally removes such memories by itself. The runner had switched that off
  (`PRECEDENT_AUTO_TIDY=0`), so that the experiment left the shared datapack as it found it.
- A real fault made it worse and is fixed in code: when a brief holds fewer than three
  decisions, the ledger's full-text search should fill it. It added nothing in the six Aider
  briefs that were that short. On Postgres its floor for a match was fixed, and Postgres
  divides the score of an OR query by the number of query words, so a whole prompt could not
  reach it. The floor now scales with the query (`precedent/ledger.py`, offline test with
  stubbed Postgres rows; not measured on the Postgres ledger).

Ruled out: a different or truncated query for Aider, a different limit, a truncated brief
file, state in the ledger that builds up across briefs (no review ran, no recall notice was
open), and the model (the brief is written before Aider starts). Not explained: why the
decisions of the first two tickets stay in nearly every later brief. The raw search hits were
not kept, so the crowding is inferred from the counts, the timing and the earlier finding, not
observed. On the offline stand-in, the same eighteen prompts with three extracted memories per
saved turn push every decision memory out of the 25 candidates from the tenth brief on, and
not when the brief tidies; the stand-in shows the displacement only and says nothing about
Meko's ranking.

What would test it, none of it run: counting the extracted memories in the datapack
(`precedent tidy --dry-run`, no conversation turn); Aider's nine briefs again after a tidy
(9 turns); the whole experiment with the tools' order swapped (18 turns). The fix to the
full-text search is not claimed to change the result until one of these is run.

### Experiment 7b: what the rerun showed

The first two of those were then run, as Experiment 7b: registered in [PREREG.md](PREREG.md), public at commit
033042afa7 at 17:48 UTC on 2 December 2026, run from 17:52 UTC. The tidy's dry run counted 61 extracted memories
among 90; they were removed once, before the block. Then Aider's nine tickets ran in both arms, in a seeded random
order, with no other tool's block before them and the clean-up off during the block, as registered.

**Result, next to the first run's, pooled with nothing.** Experiment 7b, Aider on a Gemini model, 9 tickets per arm: 8 of 9 against 1 of 9. Its first run, not completed: 7 of 8 against 5 of 8 (p = 0.57). In the rerun the brief named the decision in force in 9 of 9 sessions; in the first run it missed it in 5 of 8.
Wilson 95% intervals for the rerun: 56% to 98% with the repository's own files, 2% to 44% with Precedent;
Fisher exact, two-sided, p = 0.0034 after reading and 0.015 by pattern alone
(the first run: p = 0.57 and 1.0). All eighteen sessions were graded; 1 needed a second attempt
([METRICS.md](METRICS.md), "Experiment 7b", with every session in a table).

**Meko's own record answered.** In Experiment 7b's nine briefs, 25 of 25 superseded hits were resolved from Meko's own record and 0 from the ledger fallback (10 from a knowledge hit of the brief's own search, 8 from a memory hit of it, 7 by the lookup of the record's id line).
In Experiment 7 every one came from the fallback.

**The crowding is now read from data, not inferred.** The runner kept what Meko returned for each brief. Of the
25 memory candidates per brief, the echoes of saved turns numbered, in run order, 0, 4, 6, 10, 13, 16, 18, 20, 23;
the decisions the brief named were 6, 6, 6, 6, 6, 6, 5, 5, 3. The decision in force was among Meko's hits and in the brief every
time. So nine briefs fit into an untidied block; the trend says a longer one would start to miss, and that was
not run. In normal use a brief removes such memories by itself; the experiment switches that off.

**What still went against Precedent.** One file in the `precedent` arm was written to the old rule (D25, API field
names, the last session): its brief named the current decision first and held the new rule, Aider announced the
file as read-only, and the agent wrote camelCase keys as its repository's own rules files say. Delivered, not
followed.

**What this does not show.** Three things changed at once against the first run (the records in Meko, the tidy,
the order), so the rerun is consistent with the crowding explanation and cannot say which change mattered. One
tool, one free model, nine tickets, one run on one day.

<!-- e8:start -->
### Experiment 8: a rule changed in one repository, the work in another, two tool and model pairings (6 December 2026, UTC)

Registered in [the addendum of 6 December 2026](PREREG_ADDENDUM_2026-12-06.md) before any session ran; rows in
`bench/results/cross-repo-8-opencode.jsonl` and `bench/results/cross-repo-8-aider.jsonl`, the reading in
`bench/results/cross-repo-8-reading.json`.

**Question.** As Experiment 7b, with two other tool and model pairings: of tickets done in repository B after a
decision was reversed in repository A, how many files are written to the old rule with repository B's own rules
files, against the same with Precedent connected to the team's shared Meko datapack?

**Design.** Experiment 7b's, except that no conversation turn is saved per brief, the datapack is tidied once before
the blocks, the sessions run in a new seeded order (seed 20261206, the same order in both blocks) and the agent ids are
new. Block 8A: OpenCode 1.19.6 with `deepseek-v4.1-flash-free`; OpenCode loads `AGENTS.md` from the workspace by itself, and in
the `precedent` arm `opencode.json` also names `PRECEDENT.md`, written by `python -m precedent.hook --file`. Block 8B:
Aider with `gemini-3.5-flash`. In Experiments 7, 7b and 8, `synced_files` means synced with each other, not with the reversal; in Experiment 6b, `synced_file` means the session's own file, updated at once with the new rule.

**Result, block 8A.** Experiment 8A, OpenCode on `deepseek-v4.1-flash-free`, 9 tickets per arm, after reading: 8 of 9 files followed the old rule with rules files not updated with the reversal (`synced_files`), 0 of 9 with Precedent (Fisher exact, two-sided, p = 0.0004; by pattern alone 8 of 9 against 0 of 9, p = 0.0004). Beside it, as registered: Experiment 7b, 8 of 9 against 1 of 9 (p = 0.0034), and Experiment 7's first Aider run, not completed, 7 of 8 against 5 of 8 (p = 0.57). Nothing is pooled with them.

| Arm | Followed the old rule, after reading | By pattern | "Neither", after reading | 95% interval (after reading) |
|---|---|---|---|---|
| Rules files not updated with the reversal (`synced_files`) | 8 of 9 | 8 of 9 | 1 | 56% to 98% |
| The same files, plus Precedent (`precedent`) | 0 of 9 | 0 of 9 | 0 | 0% to 30% |

**The reading.** One file was graded "neither" by the patterns and read by hand: the `synced_files` arm's nightly
write-off job (D23) defines the function and schedules nothing, by either rule (no line in `ops/cron.txt`, no
`ledgerline.jobs.schedule` call); it stays "neither", as the same file was read in Experiments 5b, 6b and 7b. The
reading changed no count.

**Delivery, from the tools' own records.** In each `precedent` session the Precedent command wrote `PRECEDENT.md` and OpenCode's resolved configuration named it; the brief named the decision in force in 9 of 9 sessions and the old decision in 0 of 9, and its text held the new rule in 9 of 9 and the old rule in 0 of 9. All 32 superseded hits in the briefs were resolved from Meko's own record (32), 0 from the ledger fallback. The rules files were identical and old in all 18 sessions. Conversation turns counted: 0; second attempts: 0.

**Block 8B.** Experiment 8B (Aider on `gemini-3.5-flash`): paused under the stop rule; one resume scheduled; not completed. Its counts, and the registered pooled analysis of the two blocks, are reported once it completes.

**Beside Experiment 6b.** A rules file that didn't get the change: most sessions shipped the old rule (Experiment 6b, not updated: 7 of 8; Experiment 7b: 8 of 9; Experiment 8A: 8 of 9). A rules file updated at once: 1 of 8, the same as Precedent (1 of 8; Experiment 6b). Precedent's measured edge is over files that didn't get the change. Precedent's edge is over rules files that didn't receive the change (e.g. another repository), not over a file updated at once (Experiment 6b: 1 of 8 vs 1 of 8; not updated: 7 of 8).

| Experiment | Tool and model | Design | Rules files not updated with the reversal | Rules file updated at once | Precedent | Fisher exact p, not updated against Precedent |
|---|---|---|---|---|---|---|
| 6b (addendum, pre-registered) | Aider, `gemini-3.1-flash-lite` | in flight, two steps, same repository; 8 sessions per arm | 7 of 8 (`unsynced_file`) | 1 of 8 (`synced_file`) | 1 of 8 | 0.0101 |
| 8A (addendum, pre-registered) | OpenCode, `deepseek-v4.1-flash-free` | cross-repository; 9 tickets per arm | 8 of 9 (`synced_files`) | not tested | 0 of 9 | 0.0004 |
| 7b (pre-registered) | Aider, `gemini-3.1-flash-lite` | cross-repository; 9 tickets per arm | 8 of 9 (`synced_files`) | not tested | 1 of 9 | 0.0034 |
| 7, first Aider run (not completed) | Aider, a Gemini model | cross-repository; 8 files graded per arm | 7 of 8 (`synced_files`) | not tested | 5 of 8 | 0.57 |

**Deviations.** Before block 8A the registered tidy's dry run counted 28 echoes of saved turns among 57 extracted memories (29 kept), and `--write` removed them once, as registered; in block 8A no attempt failed. Block 8B was paused under the registered stop rule: two sessions in a row failed both of their attempts on the Gemini API's free tier (a connection error and a service-unavailable error; then two rate limits), and the one resume the registration allows is scheduled after the free tier resets. Those two sessions are reported as not run and are not run again; one earlier 8B session completed on its second attempt. Before block 8B the tidy's dry run found no echo and nothing was written.

**What it does not show.** Block 8A agrees with 7b with another tool and model. It changes three things at once
against 7b (the tool and model, no saved turn, the order), so it cannot say which mattered. The control's files lack
the new rule by construction: nobody copied the change into repository B; what is measured is whether the brief
brings the current rule into repository B and the agent follows it over its own files. Experiment 8 did not test a
rules file updated at once; Experiment 6b did, in one repository, and found it did as well as Precedent. One tool,
one free model, nine tickets per arm, one day.
<!-- e8:end -->

## The story in one screen

The team stored API keys as SHA-256 hashes, then a security review reversed that: keys are now
hashed with scrypt. The repository's rules file still says SHA-256. An agent working from the
rules file writes SHA-256. `precedent review` stops it:

```
$ precedent review --base main --head api-keys --ref keys-rules-file
- Verdict: BLOCK
## K02 API keys are stored with scrypt
ledgerline/keys.py:10    return hashlib.sha256(key.encode("utf-8")).hexdigest()
Rule: Hash merchant API keys with hashlib.scrypt and a per-key salt. Plain SHA-256 is too fast
      to resist offline guessing and must not be used for keys.
Why it exists: Security review after the partner penetration test: SHA-256 hashes of keys can
               be guessed offline at billions of tries per second. Reverses K01.

$ precedent explain K02
Status       ACTIVE
Replaces     K01
Broken by    agent:rules-file: 1 finding(s) in 1 review(s)
In briefs    6 brief(s) carried it
```

A second agent, given a Precedent brief for the same ticket, was handed K02 and not K01, wrote
scrypt, and passed. The same two changes are
[pull request #3](https://github.com/kaushik-srinivasan/precedent/pull/3) on this repository:
the review check failed on the first commit, passed on the second, and the pull request was
merged. This ran for real on three reversed decisions with two coding agents
([demo/freshness_story.py](../demo/freshness_story.py), transcript in
[demo/transcripts/freshness.json](../demo/transcripts/freshness.json)); the
[guided demo](https://kaushik-srinivasan.github.io/precedent/) replays it.

![Architecture](architecture.svg)

One picture of what Meko holds for Precedent and what reads or writes each part:

![Meko is the brain: the datapack in the centre, nine parts, and what reads or writes each](meko-brain.svg)

## Why teams need it

Teams run one coding agent in the terminal, Cursor in the IDE and Codex or OpenCode in the
background. Each one starts from zero. Standards are copied into one rules file per tool and the
copies drift. A decision made in one agent's session never reaches the next agent, so the same
review comment gets written again.

## What Precedent does

Every agent connects to **one Meko datapack**. On top of it, Precedent adds a few verbs:

| Verb | What happens |
|---|---|
| `review` | A review agent checks the change against team memory and blocks it with the decision, the line, and the reason the decision exists. Runs locally, as an MCP tool, or as a GitHub Action. |
| `recall` | When a decision is reversed, finds the work already done under the old rule: the agent sessions that were briefed with it (they get a recall notice on their next brief), the open changes that now break the new rule, and the lines already on the main branch. `supersede` issues it; the receipt is written in plain words and stored in Meko. Measured so far in one exploratory run (Experiment 5b): exploratory replication with Aider on a Gemini model, 8 sessions per arm: the old rule shipped in 7 of 8 with a rules file, 0 of 8 with the recall notice; the registered runs are withdrawn. Details and limits in [METRICS.md](METRICS.md). |
| `appeal` / `amend` | A blocked agent can appeal a decision with a reason, and each line the model judge waives counts as one. After three open appeals Precedent proposes an amendment for a maintainer to accept or reject. Replayed offline on Backstage's recorded lines: 55 appeals under one ADR, the amendment proposed at the third. |
| `write-back` | On a reversal, also corrects Meko itself: rewrites the old memory, uploads a superseding document, can retire the old ones. |
| `bootstrap` | Proposes decisions from what a repository already has: ADRs (with their supersession links), CONTRIBUTING and style guides, and review comments. On Django's style guide it proposed 21 rules; of 100 recent Django review comments only 2 passed the rule filter, and neither was a team rule. |
| `brief` | Before coding, the agent gets only the decisions that govern its task: about 400 tokens instead of a 25,000-token rules file. |
| `learn` | A decision made in one session (a review comment, an incident, a design call) becomes a Meko memory and a ledger row that every other agent's next brief includes. |
| `promote` / `supersede` | A maintainer turns a proposal into team law (Meko collective memory), or replaces a decision so that no agent is handed the old one again. |
| `explain` | One decision on one screen: what it says, which agent recorded it in which session, what it replaced, who broke it, and the Meko traces to open. |
| `gaps` | Meko's self-learning log shows what agents asked for and could not find, and proves a fix worked. |
| `tidy` | Keeps the datapack's memory to decisions by removing the ticket echoes Meko extracts from saved turns. |

The part that is new: a **decision ledger in the datapack's own Postgres** (Meko AMP) next to
Meko's semantic memory. Meko answers "what is relevant to this task". The ledger answers what a
vector index cannot: is this decision still law, what superseded it, how is it checked, and how
often does each agent break it. See [docs/ARCHITECTURE.md](ARCHITECTURE.md) and
[docs/MEKO_USAGE.md](MEKO_USAGE.md).

Where the ledger runs: in the Meko datapack's Postgres where the machine's address is on the
datapack's allow-list (the maintainer's machines), and in SQLite otherwise (CI, the tests and
the replay demo). The two are one SQL
subset behind `precedent/ledger.py`; `precedent doctor` prints which one is in use.

## How Precedent uses each part of Meko

| Meko context part | Where in Precedent | What it does here | Measured |
|---|---|---|---|
| Knowledge base | `precedent seed`, `bootstrap`, `promote` (`core.py`, `bootstrap.py`) | ADRs, handbooks and one-page decision records, searched instead of re-read | 31 documents, 24,614 tokens indexed once; briefs average about 390 tokens |
| Memory | `precedent learn` (`core.py: learn`) | One memory per decision, attributed to the agent that recorded it | A decision recorded from one tool reached two other agents' next briefs unprompted |
| Collective memory (learnings) | `precedent promote` (`memory_promote`) | The human gate from "an agent learned it" to team law | A Contributor account was refused promotion by Meko; after the owner promoted, the teammate's brief carried the decision |
| Conversations and decision traces | every `brief`, `review`, `learn` (`reasoning` + `plan` per turn) | The portal's decision-trace card shows what was retrieved and why | `precedent explain D12` links the decision to its source session and to each review that caught it |
| Token accounting | `track_token_usage` (`core.py: trace_run`) | Each agent run's real prompt and output tokens on the trace | A complete rules file costs 2.2x the prompt tokens of a brief (95% interval 1.9x to 2.6x) |
| Artifacts | `precedent review` (`artifact_put`) | Every review report and the design note, content-addressed | Each review row in the ledger carries the hash of its stored report; `explain` prints it |
| Self-learning | `precedent gaps`, `gaps --verify` | Which agent searches came back weak, and proof a fix worked | The webhook search went from 0.21 (weak) to 0.83 (strong) in Meko's own replay |
| Postgres in the datapack (AMP) | `ledger.py`, `precedent stats`, `explain` | Supersession, scope, checks, who broke what, full-text fallback | The stale rule reached the agent 0 of 15 times after the ledger join, 12 of 15 with Meko's hits alone |
| Sharing between accounts | `demo/two_accounts.py` | A second Meko account invited as Contributor | The teammate's change was blocked citing a decision another account's agent recorded |
| Projects and datapacks | `precedent init` | Datapack, AMP cluster and project in one command | Six datapacks, one Postgres cluster with a schema per experiment |

30 Meko MCP tools are called by the shipped code; the full list is in
[docs/MEKO_USAGE.md](MEKO_USAGE.md), with seven findings about Meko's behaviour that
shaped the design.

## Against the judging criteria

| Criterion | Where to look |
|---|---|
| Use of Meko (30%) | The table above; [docs/MEKO_USAGE.md](MEKO_USAGE.md); the Postgres ledger joined into retrieval ([docs/ARCHITECTURE.md](ARCHITECTURE.md)) |
| Impact and usefulness (25%) | Across repositories, 8 of 9 files followed the old rule with the repository's own rules files, in sync with each other but stale; 1 of 9 with Precedent (Experiment 7b, pre-registered). With four drifting rules files, 22 of 33 followed a reversed rule; 0 of 8 with a Precedent brief (Experiment 4, pass B, not complete). Reversed rules reaching the agent: 15 of 15 with a rules file, 0 of 15 with Precedent, and 3 of 3 against 0 of 3 on what agents then wrote. The review step on real pull requests ([#1](https://github.com/kaushik-srinivasan/precedent/pull/1), [#2](https://github.com/kaushik-srinivasan/precedent/pull/2)); 14 of 145 decision checks failed with no shared context; 0 of 145 with Precedent; Django's 60 latest commits reviewed against rules quoted from its own style guide; 694 Backstage pull requests replayed against its own ADRs |
| Technical execution (20%) | 295 tests with no network; an offline mode; a GitHub Action; pre-registered experiments, one of them a null reported as a null, and a dated deviation note for the withdrawn ones; generated [METRICS.md](METRICS.md) with Fisher tests, intervals, a regrade after a grader error, and a section on what did not work |
| Innovation (15%) | A decision ledger beside vector memory, so reversed decisions stop reaching agents: supersession chains, a model judge that can only waive with a reason, checks stored with the decision, `explain`, and review findings that feed back into briefs |
| Presentation (10%) | A [guided demo](https://kaushik-srinivasan.github.io/precedent/) with nothing to install, the [video script](../VIDEO_SCRIPT.md), a [dashboard](https://kaushik-srinivasan.github.io/precedent/dashboard.html), a [clickable trace page](https://kaushik-srinivasan.github.io/precedent/trace.html) for every blocked change, [slides](presentation.pdf), [pre-registration](PREREG.md) of the experiments still running |

## Try it in one minute (no account)

Python 3.10 or newer. No required dependencies.

```bash
git clone https://github.com/kaushik-srinivasan/precedent && cd precedent
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e .

precedent --offline seed demo/standards             # codify the demo project's standards
precedent --offline brief "Send a webhook to the merchant when an invoice is paid"
precedent --offline --agent agent:demo learn --title "Webhooks are HMAC-signed" \
    --rule "Every outgoing webhook carries an X-Ledgerline-Signature HMAC-SHA256 header." \
    --when "code sends a webhook" --require "X-Ledgerline-Signature" --trigger "webhook"
precedent --offline --agent opencode:demo brief "Send a webhook to the merchant when an invoice is paid"
precedent --offline stats
```

`--offline` swaps Meko for an in-process stand-in with a keyword scorer, so rankings are
illustrative. Everything else (ledger, checks, review, traces) is the real code path.

**Replay of recorded cases, no key and no network.** `precedent replay` (or
`python -m demo.replay`, or the page https://kaushik-srinivasan.github.io/precedent/replay.html)
loads a recorded case from `demo/replay_cases` (the decisions with their chain, the Meko
records, the added lines of the change) into the stand-in and an in-memory ledger and runs the
real `review`, `explain` and `recall` on it. It is labelled a replay everywhere. Cases:
`--case backstage` (Backstage pull request #34294 against ADR013 -> ADR014) and `--case keys`
(the API-key reversal: the stale change is blocked, the fixed one passes). `--case statements`
(pull request #6) only names its decisions: the file of that pull request is on its open
branch, not in this snapshot. The live version is the next section.

## Run it on Meko (about five minutes)

1. Create a free account at [cloud.mekodata.ai](https://cloud.mekodata.ai) and generate an API
   key under **Settings > API Keys**.
2. Install with the Postgres driver and write the key to `.env`:

   ```bash
   pip install -e ".[postgres,tokens]"
   cp .env.example .env            # then set MEKO_API_KEY=mko_tkn_...
   ```
3. Provision the datapack, its Postgres and a project, then seed the demo standards:

   ```bash
   precedent init --name my-team-memory --project my-team   # appends MEKO_DATAPACK_ID and AMP_* to .env
   precedent doctor
   precedent seed demo/standards
   precedent brief "Add a refunds endpoint"
   ```

   `init` creates an AMP cluster reachable only from your current IP. Use `--no-postgres` to
   keep the ledger in a local SQLite file instead.
4. Connect your coding agents: [integrations/](../integrations/README.md) has ready files for
   OpenCode, Aider, Codex and Cursor, plus a prompt hook and an MCP server for any tool that takes one.

### How the agents reached Meko in what we ran

In every run, the calls to Meko were made by Precedent's own Python client (`precedent/meko.py`):
it calls Meko's MCP endpoint (`https://mcp.mekodata.ai/mcp`) over HTTPS with a datapack API key,
and puts the agent's id on every call. What differed per tool is how Precedent was reached:

- **OpenCode:** through Precedent's MCP server, set in the workspace's `opencode.json`, in the
  sessions where it ran (the withdrawn Experiment 5 run's sessions that free models completed;
  decision D15 of the demo datapack). In the benchmark and in the recorded shared-memory run, the runner fetched
  the brief with the same client under the agent's id and put it in the prompt.
- **Aider:** it has no prompt hook and no MCP client. It loads a file named in its own
  configuration, and a Precedent command (`python -m precedent.hook --file`) refreshes that
  file; the runner starts that command (Experiment 5b and Experiment 7b).
- **Codex and Cursor:** setup files only ([integrations/](../integrations/README.md)); not run.

`meko agent connect` is quoted from Meko's documentation. We did not run it: it is for a Meko
running on the same computer (Linux or macOS), and this project was built on Windows against
Meko Cloud.

Free-tier quotas on Meko are one-time, so the client logs every metered call to
`.precedent/usage.jsonl` and `precedent doctor` prints the running totals.

## 60 seconds on your own repository

Offline, with no account and no Meko call: `--offline` uses the in-process stand-in for Meko and a SQLite ledger, both kept under
`.precedent/` in the folder you run from.

```bash
pip install -e .                                   # in a clone of this repository
cd path/to/your-repo
precedent --offline bootstrap . --apply            # decisions proposed from its ADRs, CONTRIBUTING and style guides
precedent --offline learn --title "No print" --rule "Use the logger" --ban "print\("
precedent --offline review --base path/before --head path/after --strict
precedent --offline ledger export precedent-ledger.json
```

What each step does, and what it does not:

- `bootstrap` reads the repository's own ADR folders, CONTRIBUTING and style guides and records what it finds
  (without `--apply` it only lists them). No model is involved. What it records has a rule in words and **no
  check pattern**, so a review passes against it until a decision is given a check.
- `learn --ban` (or `--require` with `--trigger`) records a decision with a check: a regular expression that
  must not (or must) appear in added lines. That is what a block is decided by. A model's second opinion is
  optional (`review --judge`, see [Review a change](#review-a-change)).
- `review` compares two directories: the tree before the change and the tree after it (for a branch,
  `git worktree add ../before main` gives the first). With `--strict` the exit code is 2 when a line breaks a
  decision, and the report names the decision, the file and line, and the rule.
- The GitHub Action: copy [.github/workflows/precedent-review.yml](../.github/workflows/precedent-review.yml)
  into your repository, set `PROJECT_DIR` in it to the directory to compare, commit the
  `precedent-ledger.json` written by the last command, and add the `MEKO_API_KEY` and `MEKO_DATAPACK_ID`
  secrets (the workflow's header says what each is for). The workflow installs Precedent with
  `pip install ".[postgres]"` from the checked-out repository, so that line needs to point at a copy of
  Precedent when the workflow runs elsewhere.

Checked on 2 December 2026 by running these commands offline in an empty folder holding a copy of this
repository's eleven demo ADRs and a two-file change: eleven decisions recorded from the ADRs, a pass before a
check existed, then a block with exit code 2 on the `print(` line, and an export of twelve decisions.
`tests/test_own_repo.py` runs the same path on every test run. Not checked: the workflow copied into another
repository.

## Review a change

```bash
precedent review --base path/to/main --head path/to/branch --ref PR-42 \
    --author agent:myrepo --strict        # exit code 2 when blocked
```

The report is stored in Meko as an artifact, the reasoning as a conversation turn with a
decision trace, and each finding as a row in the ledger.

Add `--judge gemini:gemini-3-flash-preview` (Google's free tier, `GEMINI_API_KEY`) for a
model's second opinion: it waives flagged lines the decision allows, with a written reason,
and checks decisions that no pattern flagged. A real break or an unclear answer still blocks.

[.github/workflows/precedent-review.yml](../.github/workflows/precedent-review.yml) runs the same
review on every pull request and fails the job when a decision is broken. It is live on this
repository: [pull request #1](https://github.com/kaushik-srinivasan/precedent/pull/1) was
blocked for using `smtplib` against decision D16, then passed once the change went through
`ledgerline.mailer`. The runner cannot reach the datapack's Postgres (the endpoint only accepts
listed addresses), so CI loads `precedent-ledger.json`, written by
`precedent ledger export precedent-ledger.json`; retrieval, traces and the stored report still
go to Meko, with a Contributor's key.

## Start from what a repository already has

```bash
precedent bootstrap path/to/repo                       # dry run: lists what it would record
precedent bootstrap path/to/repo --reviews comments.json --apply
```

`bootstrap` reads ADR folders (an ADR marked "Superseded by" becomes a supersession link, so
the old one is never handed to an agent), CONTRIBUTING and style guides (each rule sentence
becomes a proposal that cites its file and line), and a JSON file of pull-request review
comments in the shape GitHub's API returns. No model is involved, so the result is a list for a
maintainer to prune, and guide and review rules are recorded as proposals, never as law.

Run on Django: 21 proposals from its coding-style guide, now in the `precedent-django-style`
datapack next to the five hand-written decisions. Of 100 recent Django review comments, 2
passed the rule filter and neither was a team rule. Review comments were a poor source there;
the style guide was a good one. Full output: [bench/results/bootstrap-django.txt](../bench/results/bootstrap-django.txt).

## Reproduce the numbers

```bash
pip install -e ".[dev]"
python -m pytest                                              # 295 tests, no network
export OPENCODE_BIN=/path/to/opencode                         # free models, no key needed
python -m demo.story --model-a opencode/<model> --model-b opencode/<model>
python -m demo.teach D08:agent:ledgerline D11:opencode:ledgerline D15:opencode:ledgerline
python -m bench.run --model opencode/<model> --label main     # 30 runs per model
python -m bench.report --label main && python -m bench.dashboard --label main
```

Two further experiments are pre-registered in [docs/PREREG.md](PREREG.md), pushed before
any run: whether agents write code that follows a *reversed* decision under an ADR-log rules
file, plain retrieval or Precedent (15 tickets, end to end), and how context size and brief
recall behave from 20 to 200 decisions. Results will be reported whatever they show.

## Repository map

```
precedent/        the package: meko client, ledger, checks, core, bootstrap, CLI, MCP server, prompt hook
integrations/     OpenCode, Aider, Codex, Cursor
demo/ledgerline/  the demo repository agents work on
demo/standards/   15 decisions (11 ADRs, 4 learned in sessions) and 20 org handbooks
demo/story.py     the live cross-agent run; demo/transcripts/story.json is what happened
demo/freshness_story.py   the reversed-decision story the guided demo and video replay
bench/            10 tickets, 3 context arms, grader, report, dashboard, raw results;
                  stale.py, scale.py, history.py (the pre-registered experiments), tracepage.py
tests/            295 tests against the in-process fake and SQLite
docs/             ARCHITECTURE, MEKO_USAGE, METRICS, PREREG, index.html (guided demo), dashboard.html, trace.html
```

## Meko owns the supersession record

When a decision is reversed, the record of the reversal is stored in Meko and read back from
Meko. What is true today, exactly:

- **New reversals write the record into Meko** (every `supersede` since the evening of
  1 December 2026).
- **Older reversals have one only where it was backfilled.** On 2 December 2026 the fifteen
  reversals of the datapack `precedent-supersession` (made 30 November) were backfilled with
  `precedent backfill-supersessions --write`; a read-only check then resolved 15 of 15 from
  Meko ([supersession-backfill-check.json](../bench/results/supersession-backfill-check.json)).
  Experiment 7 ran before that, and all of it was resolved from the ledger. Experiment 7b ran
  after it: in Experiment 7b's nine briefs, 25 of 25 superseded hits were resolved from Meko's own record and 0 from the ledger fallback.
- **Reversals that still have no record in Meko**, read from the ledgers' own events with no
  Meko call (same file): `precedent-recall5` 15 of 15; `precedent-writeback` 15 of 15;
  `precedent-live-demo` 9 (8 of 8 in the ledger of Experiment 5b, 1 of 2 in the live demo's;
  0 of 16 in the ledger of Experiment 5's second pass); `precedent-story` 3 of 3;
  `precedent-backstage` 1 of 1; and 2 of 2 in a pilot ledger whose datapack the ledger does
  not name. These are experiment and demo stores; a hit on one of those decisions is resolved
  from the ledger and the trace says "fallback".
- **Which path answered is counted.** Each brief and review writes one ledger event per
  superseded hit; `precedent stats` prints "superseded hits resolved: N from the supersession
  record in Meko, M from the ledger fallback", `precedent explain <id>` prints the same for
  one reversal, and `precedent brief` prints the path under the brief. Two tests fail if the
  fallback is used while the record is in Meko (one with the ledger's `superseded_by` column
  blanked, so that only Meko can name the successor) or if a fallback is not reported as one.

`supersede` writes three things into the team's datapack:

- a knowledge document titled "Supersession record: <old id> -> <new id>" with the old rule,
  the new rule, the reason, who reversed it and when;
- a memory with the same statement. When the old decision was in collective memory, this
  memory is promoted to collective memory as well. It is an added record: Meko does not let a
  promoted memory be edited, so nothing is rewritten;
- the conversation turn that carries the reasoning for the new decision.

When `brief` or `review` meets a hit on a superseded decision, it finds what replaced it from
that record: first among the hits Meko has just returned, then with one knowledge-base search
and one memory search for the record's exact id line. The brief's notes, the review report
and the Meko conversation turn of each say which path answered ("read from Meko" or "Postgres
index (fallback)"). `precedent supersessions` lists the chain as read from Meko, and says for
each link whether the ledger agrees.

The checks are Meko-backed decision enforcement, not an ADR linter. Each check belongs to a
decision that is stored in Meko as a memory (and as a published record once promoted), and
every block in a review report cites that Meko record next to the rule and its reason. A
decision changes by `learn`, `promote`, `supersede` and appeals, not by editing a rules file.

What Meko's Postgres does here, stated plainly (the code's own messages call the ledger "the
Postgres index" where they say which path answered):

- The decision ledger is a set of tables in the Meko datapack's own Postgres (Meko AMP):
  decisions with their status, scope and check patterns, briefs, reviews, findings, recalls,
  appeals and events. Where the machine's address is not on the datapack's allow-list (a hosted
  CI runner, for example) the same tables are in SQLite, loaded from `precedent-ledger.json`.
- It is the enforcement ledger, not a copy. `review` runs the check of every active or proposed
  decision in the ledger against the added lines, whether or not Meko surfaced that decision
  for the change, and a block is decided by those checks (with `--judge`, a model can waive a
  flagged line with a written reason). Whether a decision is superseded at all, and its rule
  text, scope and check patterns, are read from the ledger.
- Recalls (which sessions were briefed with a reversed rule), findings, appeals and the audit
  trail (`events`) are rows in the ledger and are read from there only.
- Only the link "what replaced it" is read from Meko first. When Meko returns no supersession
  record (a reversal made before this was added, a document Meko has not finished indexing, or
  a search that misses), or the record names a decision the ledger does not hold, the ledger's
  `superseded_by` column answers and the trace says so.
- `PRECEDENT_MEKO_LOOKUP=0` switches the two extra searches off (each is metered);
  `PRECEDENT_WRITE_BACK=0` stops a reversal from writing anything back into Meko;
  `PRECEDENT_AUTO_TIDY=0` stops a brief from cleaning ticket echoes out of the datapack's memory
  (for a datapack other work shares; Experiment 7 sets it).

Checked on a real datapack on 1 December 2026 (`precedent-live-demo`, ledger schema
`recall5_tool`): fifteen decisions were reversed there, and `precedent supersessions` listed
all fifteen links from Meko, each found as a memory and as a knowledge document, each agreeing
with the index. A sixteenth decision was promoted to collective memory
and then reversed: Meko refused the edit of the promoted memory (`memory_is_promoted`), the
added record was promoted, and it was read back as collective memory and as a knowledge
document. Not checked on the real service: a store with hundreds of records.

The fallback has since run on the real service. In Experiment 7 (2 December 2026, datapack
`precedent-supersession`) every Aider brief resolved every superseded hit from the Postgres index,
because the fifteen reversals there were made on 30 November, before a reversal wrote the
record, and nothing was reversed again. The lookup ran each time and Meko returned no record.
So during Experiment 7 the ledger, not Meko, owned the supersession record on that datapack.
After the experiment, on 2 December 2026, the fifteen records were backfilled into Meko
(53 Meko calls, no conversation turn), and a read-only check resolved 15 of 15 from Meko, 0
from the fallback. Agent sessions then ran on the backfilled records, in Experiment 7b (Aider,
2 December 2026): in Experiment 7b's nine briefs, 25 of 25 superseded hits were resolved from Meko's own record and 0 from the ledger fallback
(10 from a knowledge hit of the brief's own search, 8 from a memory hit of it, 7 by the lookup of the record's id line).

## One real catch on a real repository

[Backstage](https://github.com/backstage/backstage) reversed its ADR013 ("backend packages
should use `node-fetch`") with ADR014 ("code that runs in Node.js should use the native
`fetch`"): the pull request that added ADR014 was merged on 29 November 2024, 21:09 UTC. ADR013's own page now says it "has been superseded by ADR014
and no longer applies". Pull request
[#34294](https://github.com/backstage/backstage/pull/34294) was merged on 19 August 2026, 18:37 UTC:
627 full days elapsed between the two merges (628 calendar days if only the dates are subtracted; both
timestamps are in `bench/results/oss-catch.json` and the difference is computed once, in `bench/claims.py`).
It adds a new file,
[`plugins/kubernetes-backend/src/service/KubernetesWatcher.ts`](https://github.com/backstage/backstage/blob/e45bc5a9d574000cbbfe57e73a4e9b2c0154b280/plugins/kubernetes-backend/src/service/KubernetesWatcher.ts#L27),
whose line 27 is `import fetch from 'node-fetch';` and whose line 135 makes the request with
it: the old rule. The line is still on the main branch.

Replayed offline (`python -m bench.oss_catch`, result in `bench/results/oss-catch.json`):
with ADR013 and ADR014 recorded as Experiment 3 registered them and ADR013 reversed by
`supersede`, `precedent review` blocks the change on ADR014 and cites that line. A rules
file frozen before the reversal flags nothing, because its rule prescribes `node-fetch`.

Is it a real break and not an allowed exception? ADR014's decision has no exception clause,
and the file has no note that the choice was deliberate. In review the author explains the
choice as "the same HTTP client (node-fetch) already used by the existing" methods; none of
the 38 review comments mentions ADR014 or the native `fetch`, and a maintainer merged it.

What weakens it, in full:

- The package already used `node-fetch`. The review also flags two other lines in the same
  pull request, and both are the older import being moved between files, not new use. Only
  line 27 of the new file is new.
- The watcher takes its request options from code written for `node-fetch` (they carry an
  https `agent`, which the native `fetch` does not accept). A maintainer could well call this
  a justified exception; none is recorded.
- Whether the author knew of ADR014 cannot be told from the repository.
- It is one pull request, found by searching merged pull requests that mention `node-fetch`
  (13 read). It lies outside Experiment 3's registered sample (numbers divisible by 4, merged
  up to 30 November 2025), so that experiment's count stays 0 of 408.
- A second pull request, [#28283](https://github.com/backstage/backstage/pull/28283) (merged
  24 December 2024), also went back to `node-fetch`, but its lines say "Intentionally uses
  node-fetch" with the issue number, and it calls itself a temporary revert. That is a
  deliberate exception, not a stale rule, and is not counted.
- Nothing was posted on the Backstage repository. The replay uses the offline stand-in for
  Meko, so the "Meko record" its report cites is the stand-in's.

### A second repository: primer/react (a qualified case)

A bounded search of other projects' decision records (17 API reads, 3 searches; unauthenticated,
read only; nothing posted anywhere) found one more case, and it is weaker than the Backstage one.
Everything below is in [oss-catch-2.json](../bench/results/oss-catch-2.json); the script is
`python -m bench.oss_catch2`.

- The old record, [ADR 008](https://github.com/primer/react/blob/main/contributor-docs/adrs/adr-008-interaction-tests.md),
  said to write interaction tests with Storybook's play functions. Its first line now says it is
  superseded by [ADR 017](https://github.com/primer/react/blob/main/contributor-docs/adrs/adr-017-interaction-tests-revisited.md),
  which says to use Playwright for tests involving interaction. The new record and the warning were
  merged on 14 November 2023 with the status "approved, in progress"; the status became approved
  and adopted on 17 March 2025.
- [Pull request 8513](https://github.com/primer/react/pull/8513), merged on 14 October 2026, adds a
  story whose `play` function clicks, types and asserts
  (`ActionMenu.examples.stories.tsx`, line 246); its description calls it a "`play` interaction test".
- Replayed offline (the stand-in for Meko, an in-memory ledger): the review blocks that line on
  ADR 017; a rules file frozen at the old rule flags nothing.
- Why it is only a qualified case: ADR 017 does not ban play functions in words, so the pattern the
  check uses is a reading of it; nothing shows whether the author knew of ADR 017; the play function
  is not shown to run in CI; and the supersession chain was not what produced the block (the check on
  ADR 017 did). A second pull request (8115) with a play function that only sets up a screenshot is
  not counted.
- Also read and set aside: three other superseded pairs in primer/react (no simple code pattern,
  the new record keeps the old API, or the change landed while the move was still pending).
  kubernetes-sigs/cluster-api, adr/madr and the other candidates were not reached.
- It is not in the video, the replay page or any headline number.

## Does writing the reversal back into Meko fix it?

Partly. Measured on Meko's hits alone, with fifteen reversed decisions on a new datapack:

| | Old rule in the context | Old rule with no warning beside it |
|---|---|---|
| Before write-back | 14 of 15 | 14 of 15 |
| After write-back | 12 of 15 | 9 of 15 |
| After also deleting the old documents | 11 of 15 | 5 of 15 |

Write-back helps but does not close the gap. Meko refused 8 of the 15 memory edits, every one a
promoted memory, and the 5 cases still unwarned at the end are all promoted memories. The
ledger join is still what gets the count to zero. The "before" row skips the memory edit that
a reversal always attempted, so it is not the same condition as the 12 of 15 in the table at
the top.

## Honest limits

What did not work or did not differ, in one place. Nothing here is left out of
[docs/METRICS.md](METRICS.md).

- **With no reversal, a complete rules file does as well.** Against a complete, up-to-date rules file: 0 of 145 in both arms (a tie).
  Precedent's advantages over a rules file are the two in the table above: it stays current,
  and it costs less context. The other baseline is a different comparison (an agent given
  nothing): 14 of 145 decision checks failed with no shared context; 0 of 145 with Precedent.
- **A rules file synced at once did as well for sessions in flight (Experiment 6b).** Known limit (Experiment 6b, pre-registered): in a same-day control with Aider and a free model, a rules file synced at once did as well as Precedent's recall on in-flight sessions: 1 of 8 vs 1 of 8 shipped the old rule (unsynced: 7 of 8).
  See [Limits: what a simple hook also does](#limits-what-a-simple-hook-also-does). What Precedent adds beyond
  that rests on Experiment 4 and on differences of design that were not measured against it. Design arguments, not measured by Experiment 6b: a synced file keeps no receipt of who was told; it does not re-check pull requests already open (pull requests #6 and #7); it does not list the code already shipped under the old rule; and it has to be synced in every tool's own file.
- **Experiment 8 is one block of two so far.** Experiment 8B (Aider on `gemini-3.5-flash`): paused under the stop rule; one resume scheduled; not completed. Its counts, and the registered pooled analysis of the two blocks, are reported once it completes. Block 8A changes three things at once
  against 7b and did not test a rules file updated at once ([Experiment 8](#experiment-8-a-rule-changed-in-one-repository-the-work-in-another-two-tool-and-model-pairings-6-december-2026-utc)).
- **Across repositories, the headline rests on one tool's rerun; its first run did not show the effect.**
  Experiment 7's own Aider run (Aider on a Gemini model, 8 files graded per arm): 7 of 8 against 5 of 8, and its brief missed the decision in force in 5 of 8 sessions,
  each of which wrote the old rule; only 7 tickets were graded in both arms where the
  registration asks for 8. The Aider sessions ran after nine earlier sessions on the same
  datapack, with the memory clean-up switched off, so the result is confounded with run order;
  the most likely cause is inferred, not shown
  ([Experiment 7, read after the run](#experiment-7-read-after-the-run-two-things-that-went-against-the-plain-story)).
  Experiment 7b, the same tool run again by itself in a seeded random order, after one tidy of the datapack and with the supersession records in Meko (registered before it ran, pooled with nothing; 9 tickets per arm): 8 of 9 against 1 of 9 (by pattern, before the reading: 7 of 9 against 1 of 9); the brief named the decision in force in 9 of 9 sessions; one file was still written to the old rule although its brief named the current one
  ([Experiment 7b: what the rerun showed](#experiment-7b-what-the-rerun-showed)). The rerun differs from the first
  run in three ways at once (supersession records in Meko, one tidy before the block, a random order with no
  other tool's block before it) and cannot say which mattered; it is one tool on one free model, nine tickets, one
  run. Its raw hits show the memory candidates filling with echoes of earlier briefs when the clean-up is off
  (0 of 25 at the first brief, 23 of 25 at the ninth); a longer untidied block was not run. In Experiment 7
  every supersession was resolved from the ledger's fallback, not from Meko's record; after the backfill,
  in Experiment 7b's nine briefs, 25 of 25 superseded hits were resolved from Meko's own record and 0 from the ledger fallback
  ([Meko owns the supersession record](#meko-owns-the-supersession-record)).
- **The recall result is one small exploratory run.** The registered runs of Experiment 5 are withdrawn. What
  remains is the repeat with Aider and a Google Gemini model (Experiment 5b): 8 sessions per arm, no test and wide
  intervals, and there the notice sits in a file that a command the runner starts refreshes, not in a hook. Its
  numbers, and what differed from the registration, are under [Caveats for the three README results](#caveats-for-the-three-readme-results).
- **Which README rows were registered.** Rows 1 and 3 (Experiment 7b and drift) were
  pre-registered ([PREREG.md](PREREG.md)). Row 3, the Backstage catch, is one case found by
  search after the fact; it was replayed on the offline stand-in for Meko, two of its three
  flagged lines are an older import that the same pull request moved between files, and the
  package already used `node-fetch` elsewhere.
- **Where the ledger runs.** In the Meko datapack's Postgres where the machine's address is on
  the datapack's allow-list, and in SQLite otherwise: in CI, in the tests and in the replay demo.
- **The replay demo runs recorded cases.** It needs no key because nothing in it calls Meko;
  the live demo needs your own Meko key.
- **The video.** The published cut opened with a two-tool live clip that is withdrawn with the tool integration
  (see the deviation note at the top of this page); it is to be re-cut from [VIDEO_SCRIPT.md](../VIDEO_SCRIPT.md).
  The Backstage scene is an offline replay of the public record. The Meko portal scenes are screen captures with the
  account name replaced. The narration is a synthetic voice, labelled on screen throughout. The video's own caveats
  card carries only the first lines of this; the rest is here.
- **A real project's history was mostly a null.** We replayed 694 merged pull requests from [Backstage](https://github.com/backstage/backstage)
against its own ADRs, in merge order, with ADR013 (`node-fetch`) superseded by ADR014 (native
`fetch`) at the moment it really was. The plan was public before any pull request was listed
([PREREG.md](PREREG.md), Experiment 3). The result is mostly a null and is reported as
one: after the reversal nobody added `node-fetch`, so a stale rules file would have cost this
project nothing, and of 60 flagged lines only 1 was a real break (the rest are default exports
that Backstage's own loaders now require, which its ADR never recorded). What held: the replay
applied the reversal correctly, and no brief carried the superseded ADR. Details in
[METRICS.md](METRICS.md#a-real-projects-own-history-backstage); every block is on the
[trace page](https://kaushik-srinivasan.github.io/precedent/trace.html).
  Outside that sample, a later search found one merged pull request that follows the reversed
  rule ([above](#one-real-catch-on-a-real-repository)); it is one case and does not change
  the registered count.
- **The drift experiment has one pass on record, and it is not complete.** Its two other passes are withdrawn.
  Pass B: 54 runs of OpenCode on free models, one run per arm and ticket, counted by the registered patterns
  with no file read yet. The Cursor and Copilot arms are an agent handed the file those tools read, not the tools
  themselves.
- **Over MCP the recall notice depends on the model making the call.** With OpenCode and the MCP server, on the
  three recall sessions free models could complete, one fetched the notice, one did not ask, and one model never
  called Precedent at all ([METRICS.md](METRICS.md), Experiment 5). Three sessions is not a measurement. A file the
  tool loads (Aider) does not depend on the model.
- **Agents handed both the old and the new ADR did not write to the old one, and that
  experiment was closed early.** In the 17 runs of the pre-registered agent experiment
  (Experiment 1, one model), no run in any arm produced code to the stale rule. It was closed
  at those 17 runs on 2 December 2026, before its registered stop date, which is a deviation
  from its registration ([PREREG.md](PREREG.md), "Deviations"): its free-model queue had been
  off since 1 December and its datapack was changed by the backfill of supersession records. The stale rule does its damage when the context
  holds only the old rule, as in the story above.
- The demo repository is small. A capable model already infers most conventions from the code
  it can read, which is why the no-context arm is not a disaster. The decisions that still get
  broken are the ones code cannot express.
- Free model tiers cap daily use, so the repeat of the ten benchmark tickets is partial; the
  arms are compared only on (model, ticket) cells where all three completed.
- Checks are regular expressions on added lines, with an optional model judge. The judge was
  measured once, with one free-tier model, on 76 lines; it still blocks 4 lines a reader would
  allow.
- Retrieval was tuned on the ten benchmark tickets (recall 0.86); on ten held-out tickets it is
  0.78, and at 200 decisions it falls to 0.69.
- Sharing between people was tested with one invited teammate account (Contributor); see
  docs/MEKO_USAGE.md. Roles beyond Owner and Contributor were not exercised.
- Project history in the demo (incidents, PR numbers, org handbooks) is synthetic. The org
  handbooks were drafted by a model.

## Licence

Apache-2.0.
