# Caveats

Everything that qualifies the numbers on the front page, in one place. The registration itself is
[PREREG.md](PREREG.md) and [the addendum of 6 December 2026](PREREG_ADDENDUM_2026-12-06.md); both are pinned and
are not edited. Produced by `python -m bench.finalize` from `bench/claims.py`; every number is checked against
its result file by `tests/test_numbers_match.py`. Every other limit: [DETAILS.md, Honest limits](DETAILS.md#honest-limits).

## Small samples, plainly

| Experiment | Status | Per arm | Without Precedent | With Precedent | Fisher exact p, two-sided |
|---|---|---|---|---|---|
| 7b, across repositories (the lead) | pre-registered, completed | 9 tickets | 8 of 9 | 1 of 9 | 0.0034 (by pattern: 7 of 9 against 1 of 9, p = 0.0152) |
| 7, its first Aider run (7b is the rerun) | pre-registered, not completed | 8 files graded | 7 of 8 | 5 of 8 | 0.57 |
| 6b, a rules file updated at once | addendum, pre-registered, completed | 8 sessions | 1 of 8 updated at once; 7 of 8 not updated | 1 of 8 | 1.0 (updated at once against Precedent); 0.0101 (not updated against Precedent) |
| 8A, across repositories, OpenCode | addendum, pre-registered, completed | 9 tickets | 8 of 9 | 0 of 9 | 0.0004 |
| 8B, across repositories, Aider | addendum, pre-registered, paused under its stop rule | no counts | none | none | none |
| 4, rules-file drift, pass B | pre-registered, not complete; by pattern, no file read yet | 33 and 8 graded runs (41 graded of 54 rows; a run that wrote no file is not graded) | 22 of 33 | 0 of 8 | no test: the pass is not complete |
| 5b, sessions in flight | exploratory, counts only | 8 sessions | 7 of 8 | 0 of 8 | no test, by design |

Eight or nine per arm is small: one ticket moves a share by 11 to 13 percentage points, and the 95% intervals in [METRICS.md](METRICS.md) are wide. Experiment 7b changed three things at once against its first run (one tidy of the datapack, the supersession records in Meko, and a seeded random order), so it cannot say which of them made the difference. Experiment 8A changed three things against 7b (the tool and model, no saved turn, the order). Experiment 8B is paused under its registered stop rule after free-tier failures; its counts and the registered pooled analysis of the two blocks are reported only if it completes. Experiment 4's drift pass is not complete and is counted by the registered patterns with no file read yet; its other two passes were withdrawn. All of it ran on free models and on an invented demo repository. Nothing here is pooled.

The lead is Experiment 7b. 7b was registered before it ran; it became the headline in the 6 December deviation note ([PREREG.md](PREREG.md)), after its result was known, when Experiment 7's primary arm was withdrawn. It is complete, and it ran on the same tool and model as Experiment 6b (Aider, `gemini-3.1-flash-lite`), with a different mechanism and design: 6b recalled sessions already running in one repository; 7b briefed fresh tickets in another. Experiment 8A agrees with it with another tool and stands beside it.

## The withdrawal (6 December 2026)

Deviation from preregistration (2026-12-06): one tool integration and all of its results were withdrawn from the public release. As a result, Experiment 5 (runs 1 and 2), Experiment 6 and the primary arm of Experiment 7 are withdrawn pending re-run with other tools, and the two-tool live demonstration is withdrawn. Experiment 4 retains about a quarter of its rows. Experiment 7b is now the headline result. All aggregates were recomputed over the remaining rows. Re-runs are covered by a dated addendum (PREREG_ADDENDUM_2026-12-06). Experiment 6 withdrawn; re-run as Experiment 6b (pre-registered addendum 5ee5449).

## Experiment 6b: a rules file updated at once

Known limit (Experiment 6b, pre-registered): in a same-day control with Aider and a free model, a rules file synced at once did as well as Precedent's recall on in-flight sessions: 1 of 8 vs 1 of 8 shipped the old rule (unsynced: 7 of 8). Registered before it ran: commit 5ee5449 was public at 11:29 UTC on 6 December 2026, before the setup at 11:34 UTC and the first session at 11:35 UTC.

Design arguments, not measured by Experiment 6b: a synced file keeps no receipt of who was told; it does not re-check pull requests already open (pull requests #6 and #7); it does not list the code already shipped under the old rule; and it has to be synced in every tool's own file.

## Experiment 8: across repositories, two tool and model pairings

Experiment 8A, OpenCode on `deepseek-v4.1-flash-free`, 9 tickets per arm, after reading: 8 of 9 files followed the old rule with rules files not updated with the reversal (`synced_files`), 0 of 9 with Precedent (Fisher exact, two-sided, p = 0.0004; by pattern alone 8 of 9 against 0 of 9, p = 0.0004). Beside it, as registered: Experiment 7b, 8 of 9 against 1 of 9 (p = 0.0034), and Experiment 7's first Aider run, not completed, 7 of 8 against 5 of 8 (p = 0.57). Nothing is pooled with them. Experiment 8B (Aider on `gemini-3.5-flash`): paused under its stop rule; no resume scheduled; not completed. Its counts, and the registered pooled analysis of the two blocks, are reported once it completes.

In Experiments 7, 7b and 8, `synced_files` means synced with each other, not with the reversal; in Experiment 6b, `synced_file` means the session's own file, updated at once with the new rule. Precedent's edge is over rules files that didn't receive the change (e.g. another repository), not over a file updated at once (Experiment 6b: 1 of 8 vs 1 of 8; not updated: 7 of 8).

**Deviations.** Before block 8A the registered tidy's dry run counted 28 echoes of saved turns among 57 extracted memories (29 kept), and `--write` removed them once, as registered; in block 8A no attempt failed. Block 8B was paused under the registered stop rule: two sessions in a row failed both of their attempts on the Gemini API's free tier (a connection error and a service-unavailable error; then two rate limits), and the one resume the registration allows has not been scheduled. Those two sessions are reported as not run and are not run again; one earlier 8B session completed on its second attempt. Before block 8B the tidy's dry run found no echo and nothing was written.

**What it does not show.** Block 8A changes three things at once against 7b (the tool and model, no saved turn, the
order), so it cannot say which mattered. The control's files lack the new rule by construction: nobody copied the
change into repository B. Experiment 8 did not test a rules file updated at once; Experiment 6b did.

## Experiment 7b and Experiment 7's first run

A rule was reversed in one repository, and the work was in another: with that repository's own rules files, in sync with each other but stale, 8 of 9 files followed the old rule; with Precedent, 1 of 9 (Aider on a Gemini model, 9 tickets per arm, in a seeded random order; Experiment 7b). Its first run, not completed, gave 7 of 8 against 5 of 8 (p = 0.57). Experiment 7b, Aider run by itself in a seeded random order, after one tidy of the datapack and with the supersession records in Meko (registered before it ran, pooled with nothing; 9 tickets per arm): 8 of 9 against 1 of 9 (by pattern, before the reading: 7 of 9 against 1 of 9); the brief named the decision in force in 9 of 9 sessions; one file was still written to the old rule although its brief named the current one. Experiment 7's own Aider run, pooled with nothing and not completed (7 tickets graded in both arms where the registration asks for 8; Aider on a Gemini model, 8 files graded per arm): 7 of 8 against 5 of 8, and its brief missed the decision in force in 5 of 8 sessions, each of which wrote the old rule. An organisation-wide shared rules repository that every repository pulls in was not tested; the control arm's files were old by construction, because nobody copied the change.

## Offline, exploratory results

Offline and exploratory, not part of any registered experiment: 3,000 generated reversal scenarios (23,975 reversed-decision tickets, chains up to 3 deep), run on an in-process stand-in for Meko, testing our ledger logic only, not Meko retrieval or live agents. The brief carried a superseded rule's text in 0 of 23,975 tickets (95% upper bound 0.02%), against 19,350 in the stand-in's raw hits, and every agent briefed with a later-reversed decision got its recall notice (41,830 of 41,830).

## Experiment 4

Four rules files, each reversal written into one of them: agents followed a reversed rule in 22 of 33 tickets; with a Precedent brief, 0 of 8. (Experiment 4, pre-registered; pass B, 41 graded runs of OpenCode on free models, not complete, counted by the registered patterns with no file read yet; its other two passes were withdrawn.)
