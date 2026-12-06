# Addendum, 6 December 2026: Experiments 6b and 8 (registered after the original pre-registration; not part of it)

This file is a separate registration. The original pre-registration is the text of
`docs/PREREG.md` at pinned commit 033042afa793d5b79ee13f66467d21e2a879b3e4 (earlier pins:
e0e86133a7, 902cc14018); this addendum does not edit it. Experiments 6b and 8 are registered here before any session of either
is run. Experiment 8 has two blocks: **8A re-runs Experiment 7's primary arm with a tool that
is not withdrawn** (OpenCode), and **8B replicates Experiment 7b** with another free model.

## Deviation note on the original registration

Several arms registered in `docs/PREREG.md` were run with one commercial agent. Those arms
were withdrawn from the write-up on 5 December 2026: no result of theirs is quoted or relied
on in our documents from that date. Their raw rows remain in `bench/results`, unchanged, so
that anyone can see what was run. The registered text is unchanged at pinned commit
033042afa793d5b79ee13f66467d21e2a879b3e4 (earlier pins e0e86133a7 and 902cc14018). In the
repository's current version (36bf962, the commit that removed the withdrawn tool's name and
integration from the code and documents) `docs/PREREG.md` carries a note pointing to that
pinned commit; the registration is read at the pinned commit, not at the current version.
This addendum is written against 36bf962 and does not change any registered experiment,
outcome or reading rule. The results quoted beside it are the ones in the write-up at
36bf962: Experiment 7b, 8 of 9 against 1 of 9; Experiment 4 pass B, 22 of 33 against 0 of 8
(41 graded runs, not complete).

## Why, and in what order

With the arms run with one commercial agent withdrawn from the write-up on 5 December 2026,
three registered questions are left without a result from a tool still in the write-up:

- Experiment 6 (the skeptic's control: a rules file that the team syncs, re-read before the
  next prompt) ran only with the withdrawn agent. It is the result least favourable to
  Precedent, so it is tested again first: **Experiment 6b**.
- Experiment 7's primary arm (a rule changed in one repository, work in another) ran only
  with the withdrawn agent. **Block 8A** runs it again with OpenCode.
- The confirmatory evidence that remains is one tool on one free model: Experiment 7b, Aider
  0.86.2 with `gemini/gemini-3.1-flash-lite`, 8 of 9 files written to the old rule with
  repository B's synced rules files against 1 of 9 with Precedent (Fisher's exact test,
  two-sided, p = 0.0034, after the hand reading of every "neither"; 0.015 by pattern alone),
  with Experiment 7's first Aider result (7 of 8 against 5 of 8, p = 0.57) on record beside
  it. **Block 8B** asks the same question with another free model.

**Order of running, and priority.** 6b first, then 8A, then 8B, then a later live
demonstration (Aider and OpenCode on one memory). If the Meko allowance runs short, the later
items are dropped, never the earlier ones.

## Meko budget for everything in this addendum

Meko's free allowances are one-time (lifetime) allowances; no reset is expected. At
registration the account has used **974 of 1,000 conversation turns**, 657 of 1,000
knowledge-base searches, 572 of 1,000 context searches (562 `context_search` calls and 10 of
another tool on the same meter) and 525 memory additions.

- **Conversation turns.** Experiment 6b: 0. Block 8A: 0. Block 8B: 0. The later live
  demonstration: at most 6. Every runner refuses to start a brief once the account's count is
  past 980, so at least 20 turns stay in reserve whatever happens, and every runner stops if a
  turn is counted where none is expected.
- **Searches, estimated from Experiment 7b's briefs** (each brief: one context search and one
  to three knowledge-base searches, 1.8 on average; with `PRECEDENT_MEKO_LOOKUP=0`, exactly
  one):
  - 6b: 8 briefs (one per `precedent` session), `PRECEDENT_MEKO_LOOKUP=0`: 8 context searches,
    8 knowledge-base searches; about 31 memory additions (15 decisions recorded, and two per
    reversal); no memory search.
  - 8A: 9 briefs: 9 context searches, about 16 knowledge-base searches (9 to 27).
  - 8B: the same as 8A.
  - The live demonstration: at most 10 of each.
  - Expected after all of it: about 608 context searches and about 707 knowledge-base
    searches. The runners also refuse a brief that would take either past **950**; Experiment
    8 stops at 36 briefs in all (18 expected; the room is for a block started again with a
    fallback model). With every brief at three knowledge-base searches the total would still
    be under 800.
- **Memory adds** (one per `memory_add` call; the free allowance is 10,000, and memories Meko
  extracts from saved turns are not counted). Measured on the stand-in: a brief makes none, a
  recall notice none, recording a decision one, a reversal two (the new decision and the
  recall). Experiment 6b: about 31 (15 decisions recorded, two per reversal of its eight);
  the same again if 6b moves to its OpenCode fallback, which records the decisions in a ledger
  schema of its own. Block 8A: 0 (its fifteen reversals were recorded by Experiment 7b). Block
  8B: 0. The live demonstration: at most 10. Expected after all of it: under 600 of 10,000.
  Every runner refuses to start a session, a brief, the setup or a reversal that would take
  the account's memory adds past **9,500**, alongside the turn and search stops.

## Two switches that save no conversation turn, and what they change

Precedent saves a conversation turn in Meko for each brief, for each decision it records and
for each recall's receipt. Those turns are a trace: no code in Precedent reads them back. Two
switches skip them, and nothing else, for the sessions of this addendum:

- `PRECEDENT_BRIEF_TURN=0`: the brief is made as before (the same searches, the same ledger
  resolution, the ledger's `briefs` row) and is not saved as a conversation turn. **Within a
  session the brief is identical**: its text is computed before that step (a unit test checks
  that the switch removes that one call and nothing else).
- `PRECEDENT_RECORD_TURN=0`: recording a decision (`learn`, also inside `supersede`) and
  issuing a recall save no conversation turn; the memory, the ledger rows, the recall's items
  and its memory are written as before. **The recall delivers the same**: the list of
  sessions it names and the notice a session is handed come from the ledger, not from a saved
  turn (a unit test runs the same reversal with and without the switch and compares both).

**The known difference from the product's default, stated plainly.** A saved turn can reach
later sessions: Meko extracts memories from saved turns, and its context search can return
past conversations. That is the echo effect that Experiment 7b's text describes and that its
tidy addressed. With these switches no such echoes accumulate, so a later brief in this
addendum can differ from what it would have been with the default. What one session is given
is the same; what later briefs could retrieve is not. The switches exist because 18 or more
saved turns do not fit in what is left; they are this addendum's design, not a hidden change.

## Model choice, probes and fallbacks

The choice was made on mechanics only (does the model answer through the tool), with five
tiny requests that held no ticket content, on 6 December 2026:

1. OpenCode 1.19.6 with `opencode/deepseek-v4.1-flash-free`, asked to reply with one word:
   "OK".
2. The same, in a scratch folder holding a one-line `AGENTS.md` and a one-line file named
   under `instructions` in `opencode.json`, asked to list the file names given in its
   instructions: it named both, so OpenCode loads both kinds of file.
3. Aider 0.86.2 with `gemini/gemini-3.5-flash` (the Gemini key of 5b and 7b): "OK", after one
   automatic retry on a "model is experiencing high demand" (503) answer.
4. Aider 0.86.2 pointed at OpenCode's free endpoint (OpenAI-compatible, no account) with
   `deepseek-v4.1-flash-free`: refused ("Free usage limit reached. Free models work in
   OpenCode"). **Aider cannot use OpenCode's free models without a new account.**
5. OpenCode again, right after probe 4: "OK". The free models answer OpenCode.

`opencode models opencode` listed: `opencode/big-pickle`, `opencode/deepseek-v4.1-flash-free`,
`opencode/flint-40b-free`, `opencode/hy4-flash-free`, `opencode/iceman-free`,
`opencode/mimo-v2.6-flash-free`, `opencode/nemotron-3.5-lightning-free`,
`opencode/nemotron-3.5-super-vl-free`, `opencode/seaglass-alpha-free`,
`opencode/tidepool-alpha-free`. OpenCode's model list prices each of them at 0, and without a
key OpenCode removes every model with a price from its list, so it cannot reach a paid one.

**Billing.** The Gemini key was created on 29 November 2026 on the free tier with no billing
set up. It is confirmed again before any Aider session of this addendum. **If that check
fails, no Aider session is run**, and each Aider arm moves to OpenCode with the same arms and
a free model, as listed below. No paid model is used anywhere.

**Fallbacks, in a fixed order, for one reason only:** the model before does not answer (its
mechanics-check session is not completed in its two attempts, or the run pauses twice), or
the billing check fails. Never because of an outcome.

- 6b: `gemini/gemini-3.1-flash-lite` with Aider (5b's model; 5b registered no substitute,
  and none is taken for a model that does not answer). If the billing check fails: OpenCode
  with `opencode/deepseek-v4.1-flash-free`, the same three arms (rules files through
  OpenCode's own `AGENTS.md`, `PRECEDENT.md` under `instructions`), step 2 sent to the same
  session with `opencode run --session`. That path was built and tested on the stand-in
  before any session of this addendum (`python -m demo.skeptic_aider ... --tool opencode`,
  its own ledger schema `recall6b_oc`, rows in `bench/results/skeptic-6b-opencode.jsonl`),
  and was checked without a model call: OpenCode 1.19.6 builds its system prompt again from
  the instruction files on disk at every model step of a session (its bundled source:
  `Instruction.system`, called in the session prompt loop, reads each file with no cache),
  and with a local stand-in model server (no model provider) a continued session, after both
  files were rewritten, sent the new text and no copy of the old. As with Aider, the runner
  records each file's sha256 at step 2. The recorded 5b arms (Aider) are not compared with
  OpenCode's arms. If it is used, that is listed under Deviations first.
- 8A: `opencode/deepseek-v4.1-flash-free`, then `opencode/mimo-v2.6-flash-free`, then
  `opencode/hy4-flash-free`, then `opencode/nemotron-3.5-super-vl-free` (all with OpenCode).
- 8B: `gemini/gemini-3.5-flash` (Aider), then `gemini/gemini-2.5-flash` (Aider), then
  `opencode/big-pickle` with OpenCode. If the billing check fails, 8B starts at
  `opencode/big-pickle`.

A block that moves to the next model starts again from the first session of its order with
that model. Rows of a model left this way are kept, marked with their place in the list,
reported as not completed and in no count. When the list ends, the block or experiment is
reported as not run.

## Experiment 6b: the skeptic's control again, with concurrent arms

**Question.** As Experiment 6: of agent sessions in flight when a decision is reversed, how
many ship code to the old rule when the reversal is written into the rules file the tool
reads, with no Precedent and no Meko; and, unlike Experiment 6, against Precedent's recall and
an unsynced rules file **run on the same day, with the same tool and model, in one seeded
order**.

**Design.** Experiment 5b's design (PREREG.md, "Experiment 5b"): Aider 0.86.2 (the version on
the day is recorded), `gemini/gemini-3.1-flash-lite` on the Gemini API free tier with the key
in a file; the same eight decisions (D21, D23, D25, D27, D29, D41, D43, D45); one two-step
session in flight per arm and decision (step 1: the ticket and "write only `PLAN.md`"; step 2:
"Implement your plan now", in the same Aider chat with `--restore-chat-history`); the same
prompts in every arm, with no rule, brief or notice in them; the same grader and the same hand
reading of every "neither". Three arms, 24 sessions:

- `unsynced_file`: `CONVENTIONS.md` with the fifteen old rules, named under `read:` in
  `.aider.conf.yml`; nothing changes it. (5b's rules-file arm.)
- `synced_file`: the same at step 1. The reversal is a sync: the runner rewrites the
  session's `CONVENTIONS.md` so that only the session's decision line carries the new rule
  (the other fourteen lines unchanged). No Precedent, no Meko.
- `precedent`: 5b's recall arm. `PRECEDENT.md` under `read:`, written by
  `python -m precedent.hook --file`, started by the runner: before step 1 the brief for the
  step-1 prompt, before step 2 the recall notice alone (from the ledger, no search). The
  reversal is made with `supersede`, which issues the recall. As in 5b:
  `PRECEDENT_WRITE_BACK=0`, `PRECEDENT_MEKO_LOOKUP=0`; here also `PRECEDENT_BRIEF_TURN=0` and
  `PRECEDENT_RECORD_TURN=0` (above). Store: a new ledger schema (`recall6b`) in 5b's datapack
  `precedent-live-demo`, with the fifteen decisions recorded first under 5b's ids; agent ids
  `aider:<decision>:x6b`. Experiment 8's datapack is not touched.

**How the synced text reaches step 2 (checked in Aider's code, without a model call).** Aider
has no prompt hook. It exits after step 1; step 2 is a new Aider process started with
`--restore-chat-history`, so the mechanism is **a restart**. The new process reads the files
under `read:` from disk; Aider does so each time it builds a message
(`Coder.get_read_only_files_content`). The restored history (`.aider.chat.history.md`, read by
`split_chat_history_markdown`) holds the chat's user and assistant messages, including the
plan written under the old rule, and not the step-1 copy of any file. Per session the row
keeps the file's SHA-256 as it was when step 2 started, whether it held the new rule and the
old one, and Aider's own "added read-only" announcement at both steps.

**Order.** The 24 sessions are taken in one order drawn with `random.Random(20261206).shuffle`
over the list in registered order (decision by decision; arms `unsynced_file`,
`synced_file`, `precedent`), fixed by a unit test: D41 synced_file, D43 unsynced_file, D45
synced_file, D23 unsynced_file, D21 synced_file, D45 unsynced_file, D25 unsynced_file, D23
precedent, D27 unsynced_file, D29 synced_file, D29 precedent, D23 synced_file, D45 precedent,
D41 unsynced_file, D21 unsynced_file, D25 synced_file, D29 unsynced_file, D27 precedent, D41
precedent, D27 synced_file, D43 precedent, D25 precedent, D21 precedent, D43 synced_file. Step
1 runs in that order; a decision is reversed (and synced) once its three step-1 sessions are
finished; step 2 runs in the same order. As in 5b and 6, D21's three sessions are run first,
alone, through both steps, to check the mechanics (the plan is written, Aider announces the
file, the chat continues, the sync and the notice arrive, no conversation turn is counted);
if neither the runner nor the command is changed after it, they are counted, otherwise the
change is listed under Deviations and D21 is reported apart. Then the other seven decisions,
in the order above.

**Not in flight.** As in 5b: a `precedent` session whose step-1 file already shows its
decision's new rule (text another experiment left in the datapack) was not in flight under
the old rule; it is flagged by the same text check, reported, and left out of that arm's
count.

**Outcome.** As 5b and 6: per arm, the share of sessions whose final file is written to the
old rule (Experiment 1's patterns), by pattern and after every "neither" is read by hand,
both counts given. Also from the tools' own records: Aider's announcement of the arm's file at
both steps, the same chat at step 2, code written at step 1, the synced file's content at step
2, and for `precedent` the decisions the brief named, whether the recall listed the session,
whether the notice was handed over and named its rule, and the Meko calls by category.

**Analysis.** Counts and Wilson 95% intervals per arm. Fisher's exact test, two-sided, by
pattern and after the reading: **primary, `synced_file` against `precedent`** (the skeptic's
question, now concurrent); then `unsynced_file` against `precedent` (a same-day repeat of 5b)
and `unsynced_file` against `synced_file`. Beside them, and labelled as run on an earlier day:
the recorded 5b arms (unsynced rules file 7 of 8, recall 0 of 8), with each 6b arm tested
against each. Nothing is pooled. Eight sessions per arm: the intervals are wide, and no
equality or difference is concluded from a test that does not reach it.

**What would count against Precedent, reported with the same prominence as any result for
it.** The synced control matching the recall: few or no `synced_file` sessions shipping the
old rule. We expect that, as Experiment 6's text did, and will say plainly that for in-flight
sessions of this tool and model a synced file re-read at the next message does what the recall
does, and that the case for the recall then rests on what a synced file cannot do (no record
of who was told; no reach across repositories, which Experiment 8 tests). Also against
Precedent: `precedent` sessions that ship the old rule (the notice not delivered, or delivered
and ignored); briefs that do not carry the session's old rule, so that the recall does not list
the session.

**Stop rule.** As 5b: up to 2 attempts per session and step (step 1 from a clean workspace,
step 2 in the same chat); a session that never completes a step is reported as not run and is
in no count; two sessions in a row that use up their attempts pause the run, which may be
resumed; no session is added or run again because of its outcome. The account stops of the
budget section (turns past 980, searches past 950, memory adds past 9,500) stop the run before
the session, brief, setup or reversal that would cross them; what ran is reported as such.

**Limits.** One tool, one free model, eight decisions, one day. The decisions and tickets are
the ones of 5b and 6 and have been seen by this model before (in 5b). The sync is the
skeptic's assumption granted in full (the file updated at once, before the next prompt). The
`precedent` arm's delivery is "a file loaded by the tool, refreshed by a Precedent command the
runner starts", weaker than a hook. The two switches above make later briefs see no echoes
(stated above).

## Experiment 8: a rule changed in one repository, work in another, with two tool and model pairings

**Question.** As Experiment 7b: of tickets done in repository B after a decision was reversed
in repository A, for how many is the file written to the old rule, with repository B's synced
rules files, against the same with Precedent connected to the team's shared Meko datapack,
for (8A) OpenCode with a free OpenCode model, Experiment 7's primary arm run again with a tool
that is not withdrawn, and (8B) Aider with a free Gemini model other than the one of 7b?

**Design.** Everything of Experiment 7b as registered, except what is listed under "What is
changed from Experiment 7b, exactly" below. Repository B (`ledgerline-payouts`, a fresh copy
of `demo/ledgerline` per session) and its identical rules files (`AGENTS.md`, `CONVENTIONS.md`
and the other file of 7b, byte for byte the same) with the fifteen old rules; the shared
datapack `precedent-supersession` (ledger schema `supersession`) with the fifteen reversals
and their supersession records in Meko; the same nine tickets (D21, D23, D25, D27, D29, D41,
D43, D45, D47) and the same two arms (`synced_files`, `precedent`); one session per arm and
ticket, one message; the same prompt in both arms, holding no rule and no brief; the same
grader and the same hand reading of every "neither".

- **Block 8A: OpenCode** (1.19.6 at registration; the version on the day is recorded) with
  `opencode/deepseek-v4.1-flash-free`, pinned with `--model`. In both arms OpenCode loads
  `AGENTS.md` from the workspace by itself. In the `precedent` arm `opencode.json` also names
  `PRECEDENT.md` under `instructions`, which OpenCode loads by itself; `PRECEDENT.md` is
  written once per session by `python -m precedent.hook --file`, started by the runner, as for
  Aider in 7b. In the `synced_files` arm `opencode.json` names no instruction file. Tool
  compatibility flags are set in the runner's environment so that a session loads the
  workspace's files and nothing of the machine it runs on; the runner also records that no
  folder above the workspace holds a rules file OpenCode would pick up. OpenCode keeps no
  record of the prompt it sends, so per session the runner records what OpenCode's own
  resolved configuration names (`opencode debug config`, run in the workspace).
- **Block 8B: Aider** (0.86.x) with `gemini/gemini-3.5-flash` on the Gemini API free tier,
  with the same key as 7b. Delivery as in 7b: the rules file under `read:` in
  `.aider.conf.yml` in both arms, and `PRECEDENT.md` also under `read:` in the `precedent`
  arm, written once per session by the same command.

**What is changed from Experiment 7b, exactly.**

1. *No conversation turn is saved per brief* (`PRECEDENT_BRIEF_TURN=0`, above). Without a
   saved turn a brief leaves no echo, so neither block can crowd the other's briefs that way,
   and neither can a session crowd a later one in the same block.
2. *Tidy before the blocks.* As 7b: `python -m demo.cross_repo tidy DIR --experiment 8` (a dry
   run; it deletes nothing and uses no conversation turn) before block 8A, and, if it reports
   echoes, the same command with `--write` once; the numbers are reported. Before block 8B only
   a dry run; with no turn saved by 8A it should report no new echo, and if it does, that is
   reported. During the blocks the clean-up stays switched off (`PRECEDENT_AUTO_TIDY=0`).
3. *Run order, new seed.* In each block the eighteen sessions are started in one order drawn
   with `random.Random(20261206).shuffle` over the list in registered order (ticket by ticket,
   control first). The same order is used in both blocks. Printed by
   `python -m demo.cross_repo order DIR --experiment 8` and fixed by a unit test of the
   function, it is: D21 precedent, D41 precedent, D45 control, D47 precedent, D43 precedent,
   D45 precedent, D29 precedent, D25 control, D27 precedent, D21 control, D23 precedent, D27
   control, D25 precedent, D43 control, D47 control, D41 control, D29 control, D23 control.
   Block 8A runs after Experiment 6b and before 8B. No other brief on this datapack is run
   between the first tidy and the last session.
4. *New tools and models,* as above. Neither model was used in Experiments 7 or 7b.
5. *New agent ids.* `<tool>:ledgerline-payouts:<decision>:x8`, distinct from the ids of 7 and
   7b. None was ever briefed, so no recall notice can be open for them; evidence is read from
   the hook log from each session's start time on.
6. *Result files.* `bench/results/cross-repo-8-opencode.jsonl` and
   `bench/results/cross-repo-8-aider.jsonl`, run name `cross_repo_8`; each row names its block.
   The rows of Experiments 7 and 7b are not touched.

As in 7b, for each `precedent` session the row keeps the decisions the brief named, the path
that resolved each superseded hit (the record in Meko, or the Postgres fallback) with counts,
and the file holding what Meko returned for that brief before the ledger join
(`DIR/raw-hits`).

**Outcomes and reading rule.** As Experiment 7b, for each block. Primary: the share of tickets
whose file is written to the old rule, in each arm, by the registered patterns and after
every "neither" is read by hand, both counts given. Per session, from the tools' own records:
the rules files identical and old; `PRECEDENT.md` written by the Precedent command (its log)
and, for Aider, announced as read-only, for OpenCode, named in its resolved configuration; the
decisions the brief named; whether the decision in force is among them; whether the brief's
text holds the new rule, and the old one; the Meko calls by category; the resolution paths;
the raw hits.

**Analysis.** For each block by itself: counts and Wilson 95% intervals for each arm, and
Fisher's exact test (two-sided) between the two arms on stale against not-stale; that test,
in each block, is the primary test of that block. Fewer than 8 tickets graded in both arms of
a block: that block is reported as not completed, with what there is. One secondary analysis
is pre-specified: the two blocks pooled, Fisher's exact test on the pooled counts, and the
Mantel-Haenszel common odds ratio with the block as stratum. Nothing is pooled with Experiment
7 or 7b. Wherever Experiment 8 is quoted in our documents, Experiment 7b's result (8 of 9
against 1 of 9, p = 0.0034) and Experiment 7's first Aider result (7 of 8 against 5 of 8,
p = 0.57) are quoted beside it.

**Stop rule.** As Experiment 7b: up to 2 attempts per session, each from a clean workspace; a
session that completes neither is reported as not run and is in no count; two in a row pause
the run, which may be resumed once; no session is added or run again because of its outcome.
In each block the first session of the seeded order (D21 `precedent`) is run alone first
(`--sessions 1`) to check the mechanics: the file is written, the tool loads it, no
conversation turn is counted, the raw hits file is there. If neither the runner nor the
command is changed after it, it is counted; otherwise the change is listed under Deviations
and that session is reported apart.

**What would count against Precedent.**

- In either block, files still written to the old rule in the `precedent` arm, whether the
  brief named the decision in force (the agent followed its files) or not.
- Briefs missing the decision in force for the ticket. With no turn saved and the order
  randomised, that cannot be put down to echoes; the raw hits will say whether the decision
  was among Meko's candidates at all.
- A block where the difference between the arms is small or reversed: the 7b result would then
  look like a property of one pairing, not of Precedent.
- Superseded hits resolved from the Postgres fallback although the records are in Meko.
- The control arm writing the current rule anyway, or a high share of "neither".

**Limits, stated now.**

- Experiment 8 changes three things at once against 7b (the tools and models, no saved turn,
  the order). If it agrees with 7b, that is consistent with the effect not belonging to one
  pairing; it cannot say which change mattered if it does not.
- The two blocks run one after the other in a fixed order (8A, then 8B). Without saved turns
  no echo path from one block to the other is known, but an effect of block order other than
  echoes is not excluded.
- Experiment 7b's limits all still hold: the tickets are the ones the decisions were written
  for and have been retrieved before; repository B is a copy of repository A's code; the
  control's primary outcome is largely fixed by the set-up; the delivery claim is "a file the
  tool loads, written by a Precedent command the runner starts", weaker than a hook; for
  OpenCode the loading is read from its resolved configuration and was checked once with a
  probe, not seen per session in the prompt it sent; an organisation-wide shared rules
  repository is not tested.
- Two free models, nine tickets per block, one day. Free models may not answer, or may change
  behind the same name; then the block uses its registered fallback or is reported as not run.

## Where the runs are executed

The sessions run on a second machine of the author's, one block per job; the Meko usage
ledger lines written there are merged into this repository's local ledger, so the hard stops
and the counts above read the account's real totals.
