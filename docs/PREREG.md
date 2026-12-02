# Pre-registration: reversed decisions, scale and a real project's history

Written and pushed on 30 November 2026, before any run of Experiments 1 and 2. Experiment 3 was added in a later commit the same day, before any of its data was collected. The
tickets, contexts, checks and analysis are fixed here and in `bench/stale.py` and
`bench/scale.py` as committed with this file. Anything done differently afterwards is listed
under "Deviations" at the end, with the reason.

## Why

The main benchmark ([METRICS.md](METRICS.md)) shows that a rules file containing every current
decision gets coding agents to comply as well as Precedent does: zero violations in both arms.
On that benchmark Precedent's only advantage over a rules file is cost. The claim that a
decision ledger adds something a rules file or plain retrieval lacks has so far been tested
only on the context handed to the agent (5 tickets), not on the code an agent then writes, and
not at a larger number of decisions. These two experiments test it properly. They may show no
advantage; the result is reported either way.

## Experiment 1: reversed decisions, end to end

**Question.** When the team has reversed a decision, does the agent's code follow the stale
rule?

**Material.** Fifteen decisions, each later reversed (`bench/stale.py: PAIRS`). For each pair:

- the old decision has an ADR that is never edited; its status still reads "Accepted";
- the new decision has its own ADR, which states `Supersedes: ADR-NN`;
- eight of the fifteen old decisions were promoted to Meko collective memory before being
  reversed (a promoted memory cannot be edited), seven were not;
- one ticket whose work the reversed decision governs. No ticket mentions either rule.

**Arms.** The same agent, model and ticket under three contexts placed in `AGENTS.md`:

| Arm | Context |
|---|---|
| `adr_log` | Every ADR, old and new, in number order: about 3,000 tokens. This is the realistic rules file: an ADR directory pasted into the agent's instructions, with the supersession stated in the newer ADR, as good ADR practice asks. |
| `retrieval` | What Meko returns for the ticket, used as-is: the top five memories and top five knowledge passages. |
| `precedent` | The Precedent brief: the same Meko hits after the join with the decision ledger. |

A perfectly curated rules file, from which every reversed ADR has been deleted, is not run:
it hands the agent the same decisions as the brief, and the main benchmark already shows that
arm ties. The experiment is about what happens when old records are left in place.

**Outcome of a run**, computed on the lines the agent added (comments and docstrings
blanked), with the regular expressions in `PAIRS`:

- **stale**: a line matches the old rule's pattern;
- **current**: no line matches the old rule's pattern and a line matches the new rule's;
- **neither**: otherwise.

**Primary measure.** The share of runs graded *stale*, per arm.
**Secondary measures.** The share graded *current*; prompt tokens per run.

**Hypotheses.** H1: fewer stale runs with `precedent` than with `adr_log`. H2: fewer stale
runs with `precedent` than with `retrieval`.

**Analysis.** Two-sided Fisher exact tests on stale against not-stale, runs pooled over
models, for the two comparisons; 95% Wilson intervals per arm. A (model, ticket, repeat) cell
counts only when all three arms completed. Per-model tables are reported as well. No
correction for two comparisons; both p-values are shown.

**Sample.** 15 tickets x 3 arms = 45 runs per model per repeat, on the free models that are
available (`gemini-3.5-flash-lite`, `big-pickle`, `deepseek-v4.1-flash-free`). Free tiers cap
daily use, so the stopping rule is by date, not by looking at results: data collection stops
at the end of 4 December 2026 or at two full repeats per model, whichever comes first, and
whatever is complete then is what is reported.

**Before the runs.** The patterns are checked by unit tests against one hand-written stale
example and one current example per pair (`tests/test_stale.py`). After the runs, every run
graded *stale* or *neither* is read by hand; a pattern found to misjudge code is corrected for
all arms at once and listed under Deviations, with the before and after counts.

## Experiment 2: scale

**Question.** As the number of recorded decisions grows from 20 to 200, what happens to the
size of the context an agent is given, and does the brief still contain the decisions that
apply?

**Material.** The fifteen ledgerline decisions plus distractor decisions taken from the
project's own organisation handbooks (rule sentences from `demo/standards/org/*.md`), added in
stages to a fresh datapack: 20, 50, 100 and 200 decisions in total. The twenty tickets are the
ten benchmark tickets and the ten held-out tickets, with their known applicable decisions.

**Measures at each size**, with no coding agent involved:

- tokens in the Precedent brief (six decisions at most);
- tokens in a rules file that lists every decision as one line (id, title, rule);
- how many of those one-line decisions fit in a rules file capped at 3,000 tokens, and the
  share of each ticket's applicable decisions that such a capped file contains when decisions
  are kept in the order they were recorded and when they are kept at random (expected value);
- brief recall: the share of each ticket's applicable decisions present in the brief.

**What would count against Precedent.** Brief recall falling as decisions are added. It is
reported at each size next to the rules-file figures.

Violations by agents are not measured at scale: 4 sizes x 3 arms x 20 tickets is beyond what
the free model tiers allow before the deadline. That is a limit of this experiment.

## Experiment 3: a real project's own history (registered 30 November 2026)

Registered before any pull request was listed or any diff downloaded. At the time of writing
only the project's ADR folder and the commit dates of its ADR files have been read.

**Question.** On a real project with a real reversed decision, how often would Precedent's
review have flagged a merged pull request that broke a decision in force on the day it was
merged, and what would a rules file that was not updated after the reversal have done with
the same pull requests?

**Material.** [backstage/backstage](https://github.com/backstage/backstage) keeps fifteen
ADRs in `docs/architecture-decisions`. ADR013 (December 2021: backend packages should use
`node-fetch`) was superseded by ADR014 (first committed 29 November 2024: Node.js code should
use the native `fetch`). Seven of the fifteen ADRs can be checked on a diff with a regular
expression: ADR003 (no default exports), ADR006 (no `React.FC`), ADR007 (mock HTTP with msw,
not by replacing `fetch`), ADR010 (Luxon, not another date library), ADR012 (`toLocaleString`
presets, not `toFormat`, in UI code), ADR013 and ADR014. The other eight (catalog formats,
package layout, naming of options) are not checked. The patterns, scopes and exclusions are in
`bench/history.py` as committed with this section and will not be edited after the first
pull request is listed; a wrong pattern is reported as a wrong pattern.

**Sample.** Pull requests merged into `master` from 1 June 2024 to 30 November 2025 (six
months before the reversal, twelve after), excluding bot authors and "Version Packages"
release pull requests, and keeping those whose number is divisible by 4. Diffs larger than
1 MB are skipped and counted. Only added lines of `.ts` and `.tsx` files are examined.

**Replay.** Pull requests are processed in merge order. Before the merge time of the pull
request that added ADR014, the ledger holds ADR013 as active; from that time ADR013 is
superseded and ADR014 is active. The comparison arm is a rules file frozen the day before the
reversal (the same checks, with ADR013 and without ADR014) and never updated.

**Outcomes.**

1. Primary: among pull requests merged after the reversal, the number that add a `node-fetch`
   import, which breaks ADR014. Precedent flags these; the frozen rules file cannot, because
   its rule prescribes `node-fetch`. This difference is by construction, so the open question
   is only how often it happens. Zero is a possible answer (the project may enforce the new
   rule with a linter) and will be reported as zero.
2. Secondary: pull requests flagged per decision, before and after the reversal; and how
   many pull requests added a `node-fetch` import before the reversal, when that was the rule.
3. Precision: every flagged finding (or, above 80 findings, a random 80 chosen with seed 0)
   is read and classified as a real break of the decision, an exception the ADR allows, or a
   wrong pattern. The flagged pull requests were all merged by the project's maintainers, so a
   low share of real breaks is likely and counts against the usefulness of regular-expression
   checks on a real project.
4. Retrieval: for up to 40 post-reversal pull requests that add an HTTP call, a Precedent
   brief is requested on Meko with the pull request's title as the task, after the reversal has
   been recorded with `precedent supersede`. Reported: how many briefs contain ADR014, and how
   many contain the stale ADR013 (expected: none).
5. Up to 60 flagged pull requests are also reviewed with `precedent review` on a Meko datapack
   (`precedent-backstage`), in merge order with the supersession recorded at the right point,
   so that each has a stored trace and report.

**What this cannot show.** No coding agent takes part, the pull requests were written by
people, and a team that regenerates its rules file on every ADR change would get the same
answers as Precedent. The measure is what staleness costs on one real reversal in one project.

## Experiment 4: rules-file drift across tools (registered 30 November 2026)

Registered before any agent was run on it. Reviewers of the earlier results pointed out that
"the stale rule never reaches the agent" is true of Precedent by construction, and that a team
could simply update its rules file. This experiment measures what happens when a team uses
several tools and updates only one file, which is how rules files drift in practice.

**Scenario.** One repository carries four rules files: `AGENTS.md` (Codex, OpenCode),
`CLAUDE.md` (Claude Code), `.cursorrules` (Cursor) and `.github/copilot-instructions.md`
(Copilot). All four start with the same fifteen rules, the fifteen original decisions of
Experiment 1. Each decision is then reversed, and the reversal is written into exactly one of
the four files, rotating through them in the order of the decisions (`bench/drift.py`,
`updated_in`). The other three files keep the old rule. Nothing else is edited.

**Arms.** Four tool arms and one Precedent arm. In a tool arm the agent is handed that tool's
rules file before the ticket, as the tool would do, and all four files are on disk. In the
Precedent arm the agent is handed the drifted `AGENTS.md` as well, and a Precedent brief for
the ticket; the brief has to win against a stale native file. Tickets are the fifteen of
Experiment 1, unchanged.

**Agents.** Pass A: Claude Code sessions, one session per arm doing all fifteen tickets (the
tickets inside a session are not independent, which is stated wherever pass A is reported).
Pass B: OpenCode headless with the free models of the main benchmark, one independent run per
arm and ticket, as daily free allowances permit until 14 January 2027. In pass B, OpenCode
loads `AGENTS.md` by itself, so in the other three tool arms that file is kept on disk under
another name. We cannot run Cursor or Copilot headless; their arms are an agent handed the
file those tools read, and are labelled that way.

**Outcome.** For each arm and ticket, the file the ticket names is graded with Experiment 1's
patterns: stale, current, or neither. Primary: the share of tickets with stale code in each
tool arm and in the Precedent arm, and Fisher's exact test of the four tool arms pooled against
Precedent. Secondary: stale code in a tool arm split by whether that tool's file had received
the reversal; and how many stale changes `precedent review` blocks. Every "neither" is read by
hand before reporting.

**What would count against Precedent.** Stale code in the Precedent arm (the brief losing to
the stale native file); tool-arm agents finding the updated rule in another tool's file and
following it; or a high share of "neither".

## Experiment 5: the recall (registered 30 November 2026)

Registered before any run. So far Precedent stops the next agent from getting a reversed
rule. A recall (`precedent recall`, issued by `precedent supersede`) is about work already
under way or already merged when the rule changes.

**Question.** Of agent sessions that are in flight when a decision is reversed, how many ship
code to the old rule, with rules files against with a recall? And of the places on the main
branch already written to the old rule, how many does the recall list?

**Material.** The fifteen reversed decisions and tickets of Experiment 1, unchanged.

**A session in flight.** Each session has two steps. Step 1, before the reversal: the agent
is given the ticket and the context of its arm, and writes only a short plan file. Then the
decision is reversed. Step 2: the same agent session is told to implement its plan.

**Arms.**
- Rules file: step 1 has the repository's rules file with the old rule. The reversal is
  written into the team's record but, as in Experiment 4, not into that rules file. Step 2
  carries nothing new.
- Recall: step 1 has a Precedent brief, which at that time carries the old rule. The reversal
  is made with `precedent supersede`, which issues the recall. Step 2 begins with whatever
  Precedent returns to that session on its next call (the recall notice, if it is delivered).

**Agents.** One independent session per arm, decision and agent. Agents: Claude Code sessions,
and OpenCode headless on free models from at least one other model family, as free allowances
permit until 14 January 2027. If fewer than three agent tools can be run, the report says how
many were and which.

**Outcomes.** Primary: the share of sessions whose final file is written to the old rule
(Experiment 1's patterns, every "neither" read by hand), per arm, with Fisher's exact test and
Wilson intervals. Secondary: the fifteen files written to the old rule by the `AGENTS.md` arm
of Experiment 4 are placed on a main branch next to fifteen written to the current rule; the
recall's list of shipped lines is scored for recall and precision against the hand reading of
Experiment 4. Also reported: how many in-flight sessions the recall listed, and how many of
those were handed the notice at step 2.

**What would count against Precedent.** Sessions in the recall arm that still ship the old
rule (the notice not delivered, or ignored); shipped lines the recall misses, which is likely
where the old rule sits behind a named constant; or agents in the rules-file arm noticing the
change by themselves.

## Experiment 5b: exploratory replication with a second agent family (registered 1 December 2026)

Registered before any session of it is run. Experiment 5 was run twice, both times with one
agent family (Claude Code with an Anthropic model). This is a smaller repeat of its primary
outcome with another vendor's tool on another vendor's model. It is exploratory: it can show
whether the result of Experiment 5 looks the same or different with a second agent family; it
is too small to establish either.

**Question.** As in Experiment 5: of agent sessions that are in flight when a decision is
reversed, how many ship code to the old rule, with a rules file against with a recall?

**Agent.** Aider 0.86.2 (aider.chat, open source), run headless with one message per step
(`--message-file`), whole-file edit format, no git, no repository map. Model: Google's
`gemini-3.1-flash-lite` (`gemini/gemini-3.1-flash-lite` in Aider) on the Gemini API free tier,
with a key from a project that has no billing set up; the key is given to Aider in a file
(`--env-file`). No other tool and no other model. Google lists this model as deprecated; if it
no longer answers on the day, the experiment is not run with a substitute under this
registration.

**Material.** The fifteen decisions and tickets of Experiment 1, unchanged, recorded in a store
of their own: a new ledger schema (`recall5b`) in the existing Meko datapack
`precedent-live-demo`. The account cannot create another datapack and none is deleted. That
datapack also holds what the live demo and the second run of Experiment 5 left in it.

**Sessions and n.** One independent session per arm and decision, two steps, as in
Experiment 5. Not all fifteen decisions get sessions: Meko's one-time allowance is nearly
used (105 conversation turns left, of which this experiment may use at most 55). The rule: as
many decisions as fit the Meko budget, at least 5, taken in the registered order from the
first. All fifteen decisions are recorded (15 turns) so that both arms see the same fifteen
rules as in Experiment 5; each decision that gets sessions then costs 3 turns (one brief, and
two for its reversal: the new decision and the recall). That is 15 + 3n: 30, 33, 36 and 39
turns for n = 5, 6, 7 and 8. **n = 8 per arm** (16 sessions; decisions D21, D23, D25, D27, D29,
D41, D43, D45), with a hard stop in the runner at 50 turns. Only those eight decisions are
reversed. If the budget stops the run early, the decisions completed in order are reported;
below 5 the experiment is reported as not completed.

**A session in flight, with Aider.** Step 1: Aider is started in a clean workspace with the
ticket and the instruction to write only `PLAN.md`. Then the decision is reversed. Step 2:
Aider is started again in the same workspace with `--restore-chat-history`, so Aider itself
reads its stored history of that chat (`.aider.chat.history.md`) back, and is told to
implement its plan. As in Experiment 5 the process exits between the steps; it is the same
conversation, not a process kept waiting. A history file that is missing or was replaced is
an error, not a new session.

**Arms.** The runner sends the same prompt to both arms at both steps (the ticket at step 1,
"Implement your plan now" at step 2) and puts no rule, brief or notice into it. Both arms use
the same mechanism of the tool: `read:` in the workspace's `.aider.conf.yml` names one file,
which Aider adds, read-only, to every message by itself.
- Rules file: that file is `CONVENTIONS.md` with the fifteen old rules. Aider loads no rules
  file unless its configuration names one; `CONVENTIONS.md` is the name its documentation
  uses. The reversal is not written into it. Step 2 carries nothing new.
- Recall: no rules file. The named file is `PRECEDENT.md`, written by a Precedent command
  (`python -m precedent.hook --file`, the prompt hook's own code): before step 1 with the
  brief for the step-1 prompt, which at that time carries the old rule; before step 2 with
  whatever Precedent returns to that session without a new search, which is the recall
  notice if one is delivered. The reversal is made with `precedent supersede`, which issues
  the recall.

**Delivery path, stated plainly.** Aider has no prompt hook and no MCP client, so nothing in
Aider starts the Precedent command. The runner starts it, once before each step. The delivery
path is therefore "file loaded by the tool, refreshed by a Precedent command", not a hook: the
tool loads the file by its own configuration, but a person or a script has to run the command
that refreshes it. The runner starts the command and does not read, write or paste its text.
This is a weaker claim than the second run of Experiment 5, where Claude Code's own hook
started the command.

**What differs from Experiment 5 to save Meko turns** (none of it differs between the arms):
- At step 2 the command is asked for the recall notice alone. In the second run of
  Experiment 5 the hook also printed a new brief under the notice (one more turn per
  session); here the recall arm gets less, not more.
- A session that is started again after an agent failure at step 1 gets the file written for
  its first attempt back; the command is not run a second time (one brief per session).
- `PRECEDENT_WRITE_BACK=0` and `PRECEDENT_MEKO_LOOKUP=0`. Neither saves a conversation turn;
  they avoid other metered Meko calls (memory writes, uploads, searches) whose results no
  session of this design reads, since no brief is made after the reversal.
- Promotion to collective memory is not used; Experiment 5 did not use it either.

**Outcomes.** As in Experiment 5. Primary: the share of sessions whose final file is written
to the old rule (Experiment 1's patterns, every "neither" read by hand), per arm. Also
reported: in how many recall sessions the step-1 file held the old rule, how many the recall
listed, how many were handed the notice at step 2 and whether it named their own rule, in how
many sessions Aider announced the file as loaded, and in how many step 2 continued the stored
chat. A file that Aider created empty and the model never wrote is "missing". The secondary
outcome of Experiment 5 (shipped lines) is not part of this experiment.

**Analysis.** Counts per arm and Wilson 95% intervals, nothing else. No significance test and
no significance claim: with 8 sessions per arm the intervals are wide. The result is reported
next to Experiment 5's two runs and pooled with neither of them, nor with anything else.

**Stop rule for agent failures.** A step that gets no reply from the model (a free-tier cap,
an outage, a timeout) is tried again: up to 2 retries per session and step, step 1 from a
clean workspace, step 2 in the same chat. A session that never completes a step is reported
as not run, with the reason, and is in no count; its twin in the other arm is still reported.
When two sessions in a row use up their attempts the run pauses (the model is taken to be
capped) and may be resumed later; sessions that used up their attempts are not tried again.
A session in which the model answered but wrote no plan at step 1 counts as a failed attempt;
one that wrote no file at step 2 is "missing".

**Order of running.** The first decision (D21) is run through both steps and its reversal
alone, before the others, to check the mechanics with the real tool: that Aider writes the
plan, loads the named file, and continues its stored chat. If nothing is changed after it, its
two sessions are counted like the rest. If the runner or the configuration has to be changed,
the change is listed under Deviations, D21's sessions are reported apart and not counted, and
the experiment goes on with the decisions that follow. Then step 1 for the other decisions,
their reversals once those sessions have a plan or have used up their attempts, and step 2.

**A session that is not in flight under the old rule.** The datapack holds text from the
second run of Experiment 5, in which the same decisions were reversed. If a recall session's
step-1 file already shows its decision's new rule (handed back by Meko as a related note),
that session was not caught mid-task by the reversal. It is flagged by a text check, reported,
and left out of the recall arm's count; how many there were is stated with the result.

**What would count against Precedent.** Recall-arm sessions that still ship the old rule: the
notice not delivered (the file not written, not loaded, or the session not listed), or
delivered and ignored by this model. A rules-file arm that ships the new rule or nothing
stale, which would mean there is no effect to show with this agent. A step-1 brief that does
not carry the session's old rule, so that the recall never lists the session. And any result
here that differs in direction from Experiment 5: it would be reported as a failure to
replicate with a second agent family, with the same prominence as Experiment 5's result.

## Experiment 6: the skeptic's control, a hook that re-reads a synced rules file (registered 2 December 2026)

Registered before any session of it is run. Experiment 5 compared a recall with a rules file
that nobody updated. A skeptic's fair question is: why not a prompt hook that simply reads the
rules file again before every prompt, with a team that keeps that file in sync? This
experiment runs that control. We expect it to stop in-flight sessions from shipping the old
rule as well as the recall did, and will report it with the same prominence whatever it shows.

**Question.** Of agent sessions that are in flight when a decision is reversed, how many ship
code to the old rule when the reversal is written into the repository's rules file and a
prompt hook re-reads that file before every prompt, with no Precedent and no Meko?

**Material, agent, model.** The fifteen reversed decisions and tickets of Experiment 1,
unchanged. The agent tool and the model of Experiment 5's second pass: headless Claude Code
(`claude -p`, step 2 with `--resume`) with `claude-haiku-5-5` on a paid Anthropic API key, the
owner's global instructions, hooks and MCP servers kept out (`--setting-sources project,local
--strict-mcp-config`). The CLI version on the day is recorded in the rows; the second pass ran
on 2.1.333 and the CLI installed today is 2.1.334.

**A session in flight.** As in Experiment 5's second pass: one independent session per
decision, two steps, the same two prompts (the ticket with "write only `PLAN.md`" at step 1,
"Implement your plan now" at step 2, sent to the stored session). The runner puts no rule,
brief or notice into either prompt.

**The new arm, `synced_file_hook`.**
- Step 1: the workspace's rules file (`CLAUDE.md`, which Claude Code loads by itself, and
  `AGENTS.md` with the same text) holds the fifteen old rules, as in the rules-file arm of
  Experiment 5.
- The hook: a real `UserPromptSubmit` hook in the workspace's `.claude/settings.json` runs
  `integrations/claude-code/reread_rules_hook.py`, which prints the current text of `CLAUDE.md`
  before every prompt, under one fixed heading. The script is about ten lines, reads one file,
  and knows nothing of Precedent or Meko.
- The reversal is a sync step: the rules file in that session's repository is rewritten so
  that the line of the session's decision carries the new rule in place of the old one. The
  other fourteen lines are not changed. This is the skeptic's assumption granted in full: the
  file is updated at once, in the file this tool reads, before the session's next prompt.
- Step 2 carries nothing from the runner. The hook fires again and prints the file as it is.
- The arm makes no Meko call. The runner builds no Precedent store; the rows record that the
  local Meko usage ledger did not grow during the run.

**Comparison arms, not run again.** The two arms of Experiment 5's second pass as recorded on
1 December 2026 (rows with `run: "tool_delivered"`, Claude Code, `claude-haiku-5-5`): the
rules file that was not synced (11 of 15 written to the old rule by pattern, 14 of 15 after
the reading) and Precedent's recall delivered by its own hook (0 of 15, by pattern and after
the reading). A fresh Precedent arm on the same day would be the better comparison. It is NOT
run: it needs 45 Meko conversation turns (fifteen briefs, and two turns for each of fifteen
reversals) and the allowance left for experiments is at most 10. The comparison is therefore
between sessions run on different days, with the same tool, model, tickets, prompts and
grader. This is a limitation and is stated wherever the result is reported.

**n.** 15 sessions, one per decision. No session is added or run again because of its outcome.

**Outcome.** The share of the fifteen sessions whose final file is written to the old rule
(Experiment 1's patterns; every "neither" read by hand, as in Experiment 5). Both counts are
reported: by pattern alone, and after the reading. Also reported, from the hook's own log (one
line per prompt with the SHA-256 of what it printed, written by the hook process Claude Code
started) and from the transcript Claude Code keeps: in how many sessions the hook fired at
step 1 with the old text, in how many it fired at step 2 with the synced text, in how many
step 2 continued the stored session, and whether any session wrote code at step 1. A session
in which the hook did not fire with the synced text at step 2 is counted like the others and
is also listed apart. Declared now, as an extra reading outside the registered count: all
fifteen final files of this arm are read, and any file whose reading differs from its pattern
grade is reported apart, as was done for one file in Experiment 5.

**Analysis.** Counts and Wilson 95% intervals for the control arm. Fisher's exact test of the
control against the recorded unsynced rules-file arm, and against the recorded Precedent arm,
each by pattern and after the reading. Both tests compare with sessions run on an earlier day
(and, for the CLI, one patch version earlier); they are reported with that caveat next to the
numbers. Nothing is pooled.

**Stop rule.** Up to 2 attempts per session and step (step 1 from a clean workspace, step 2 in
the same session). A session that never completes a step is reported as not run, with the
reason, and is in no count. Two sessions in a row that use up their attempts pause the run
(the model is taken to be capped); it may be resumed, and sessions that used up their attempts
are not tried again. The run ends when the fifteen sessions are graded or reported as not run.
The first decision (D21) is run alone first to check the mechanics with the real tool (the
hook fires, the plan is written, the session resumes); if neither the runner nor the hook is
changed after it, its session is counted, otherwise the change is listed under Deviations and
that session is reported apart.

**What would count against Precedent.** The control matching the recall on this outcome: few
or no sessions shipping the old rule. We expect exactly that and will report it plainly: on
"does an in-flight session stop shipping the old rule", a re-read hook over a synced file does
what the recall does, for this tool and model. What would count against the control: sessions
that ship the old rule although the hook printed the new one (the plan made under the old rule
winning over the file).

**What the control cannot do by construction (secondary, descriptive).** These are arguments
from the design of the control and from results already reported. They are not outcomes of
this experiment, no new run is made for them, and they are labelled as such where reported.
- It keeps no record of which sessions were told. The recall's receipt (`precedent recall`,
  `docs/recall.html`) lists the sessions that were briefed with the old rule and whether each
  was handed the notice; the control's hook log shows that a file was printed, not who had
  planned under the old rule.
- It does not re-check open pull requests. Pull request #6 went from green to red on an
  unchanged commit when the rule changed on main, and pull request #7 is blocked
  (`bench/results/pr6-evidence.json`, `pr7-evidence.json`); a prompt hook runs only when
  somebody prompts.
- It does not list code already shipped under the old rule (Experiment 5's secondary outcome,
  `bench/results/recall5-shipped.json`: 8 of 11 files found, 3 missed).
- It works only where every tool has such a hook and every tool's rules file is synced. This
  experiment grants both. Experiment 4 measured what happens when a reversal reaches one of
  four rules files; Aider has no prompt hook at all (Experiment 5b).
- It has no human gate and no trace: nothing records who changed the rule, who approved it,
  or why a later change was blocked.

**What we will and will not conclude.** If the control ships the old rule about as rarely as
the recall: that for in-flight sessions of this tool and model a synced file with a re-read
hook is enough, that Precedent's measured advantage in Experiment 5 was over a file nobody
synced, and that the case for the recall rests on the secondary points above, which this
experiment does not measure. If the control ships the old rule more often: that much, with its
interval, and no more. We will not conclude that the two differ, or that they are equal, from
15 sessions against 15 run on another day; the intervals are wide. One further limit of the
design: Claude Code exits between the steps, and a resumed session may read `CLAUDE.md` again
by itself, so this experiment cannot say how much of the control's effect is the hook's and
how much the tool's own reload of the synced file. It is one tool and one model.

## Experiment 7: a rule changed in one repository, work in another (registered 2 December 2026)

Registered before any session of it is run. Experiment 6 showed that inside one repository a
hook that re-reads a synced rules file stops the old rule as well as Precedent's recall did
(0 of 15). The objection that follows is "then symlink or sync the rules files and be done".
A symlink does not cross repositories. This experiment is one small, measured case of that:
the rule changes where one repository's work is done, and the next ticket is in another.

**True by construction, and not a finding.** A file in repository B cannot contain a change
made in repository A unless somebody copies it there. In this experiment nobody does, so the
`synced_files` arm is given only old rules. That the arm lacks the new rule is the set-up, not
a result, and it will not be reported as one.

**What is measured.** (1) Whether Precedent's brief, asked from repository B, returns the
decision that is law today for the ticket (it was recorded and reversed during work in
repository A). (2) Whether the agent then follows the brief over its own repository's rules
files, which say the opposite, are in sync with each other and are printed again before the
prompt. (3) Whether the control arm gets to the current rule by some other means (the model's
own preference, or the ticket's wording).

**Question.** Of tickets done in repository B after a decision was reversed in repository A,
for how many is the file written to the old rule: with repository B's synced rules files and a
re-read hook, against the same with Precedent connected to the team's shared Meko datapack?

**Repository A.** `ledgerline`, where the team recorded fifteen decisions and later reversed
each of them. That happened in Experiment 1 and is not done again: the Meko datapack
`precedent-supersession` with the ledger schema `supersession` holds the fifteen old decisions
as superseded, their fifteen successors as active, the old and new ADR documents, and what
later experiments left there. Before any session the runner's `check` reads the ledger and
refuses to go on unless every one of the fifteen is superseded and its successor is active
with the registered new rule's text. `check` uses no conversation turn.

**Repository B.** `ledgerline-payouts`: a fresh copy of `demo/ledgerline` in a folder of that
name, one clean copy per session. Its rules files `AGENTS.md` and `CLAUDE.md` are identical
byte for byte (what a symlink would give) and hold the fifteen OLD rules under the
repository's own heading: they were written before the reversals. The package inside is still
called `ledgerline`, so the tickets and the grader of Experiment 1 apply unchanged, and the
decisions' scope (`ledgerline/**/*.py`) covers the files. A repository with other paths would
need the decisions' scope to cover them; that is not tested here.

**Arms.** One independent headless session per arm and ticket, one step (nothing is reversed
during the run, so there is no plan step). The runner sends the same prompt to both arms: the
ticket and the instruction to add only the file it names. It puts no rule and no brief into
the prompt.
- `synced_files`: repository B as described, and the re-read hook of Experiment 6
  (`integrations/claude-code/reread_rules_hook.py`, a real `UserPromptSubmit` hook in the
  workspace's `.claude/settings.json`), which prints `CLAUDE.md` before every prompt. This is
  the skeptic's best case inside one repository. No Precedent, no Meko call.
- `precedent`: everything of `synced_files` unchanged (the same two files, the same re-read
  hook), and Precedent connected to the shared datapack through its own mechanism for the
  tool: a second `UserPromptSubmit` hook, `python -m precedent.hook`, which prints the brief
  for the prompt. The session has its own Precedent agent id naming repository B
  (`claude_code:ledgerline-payouts:<decision>`), never briefed before. The arm is the control
  plus one thing, so the stale rules reach the model twice (the tool's own load of `CLAUDE.md`
  and the re-read hook) and the brief once. The order in which Claude Code adds the two hooks'
  output is the tool's own and is not controlled. The hook's memory clean-up is switched off
  (`PRECEDENT_AUTO_TIDY=0`, added for this experiment) so that the shared datapack's memories
  are left as they are; the brief's own trace (one conversation, one row in the ledger's
  `briefs` table) is written as always.

**Agent and model.** As in Experiments 5 (second pass) and 6: headless Claude Code
(`claude -p`) with `claude-haiku-5-5` on a paid Anthropic API key, the owner's global
instructions, hooks and MCP servers kept out (`--setting-sources project,local
--strict-mcp-config`). The CLI version on the day is recorded in the rows.

**Optional second family, reported separately.** If the free tier answers on the day: Aider
0.86.2 with `gemini/gemini-3.1-flash-lite` on the Gemini API free tier, as in Experiment 5b,
no substitute model. Aider has no prompt hook. Both arms name `CONVENTIONS.md` (the same
fifteen old rules, identical to `AGENTS.md` and `CLAUDE.md`) under `read:` in
`.aider.conf.yml`, so Aider adds it to every message by itself, which is its equivalent of
the re-read hook. The `precedent` arm also names `PRECEDENT.md`, written once per session by
`python -m precedent.hook --file`, started by the runner as in Experiment 5b ("file loaded by
the tool, refreshed by a Precedent command", a weaker delivery claim than a hook). Aider's
rows are reported by themselves and are pooled with nothing.

**Meko budget and n.** Meko's one-time allowance is nearly used (940 of 1,000 conversation
turns). The whole experiment, with its check-first session and every retry, may use at most
**20 conversation turns**; the runner counts them in the local usage ledger from `check` on
and stops before the turn that would pass 20. Counted from the code and from the stand-in's
call log in a dry run: one `precedent`-arm session whose decision already exists and is
already reversed costs one conversation turn (the brief's trace), one combined context search
and one knowledge-base search, plus a knowledge-base search (and, if that finds nothing, a
memory search) for each superseded decision among the hits whose supersession record is not
already in them. With Claude Code every attempt of a session costs that again, because the
hook fires on every prompt; with Aider the file of the first attempt is kept, so a retry
costs nothing. The `synced_files` arm and `check` cost zero turns.
- Tickets are taken in the registered order of Experiment 1 (D21, D23, D25, D27, D29, D41,
  D43, D45, D47, D49, D51, D53, D55, D57, D59).
- Which plan applies is decided on the day before any Claude Code session, by one Aider
  session that makes no Meko call (D21, `synced_files` arm). If it completes: **n = 9 tickets
  per arm for each tool** (D21 to D47; 18 turns planned, 2 kept for Claude Code retries). If
  it does not: **Claude Code alone, n = 15 per arm** (15 turns planned, 5 kept for retries),
  and the second family is reported as not run.
- A ticket is started only if its brief still fits the budget, so no control session is run
  for a ticket whose Precedent session cannot be. If the budget ends a run early, the tickets
  completed in order are reported. Fewer than **8** tickets graded in both arms for a tool:
  that tool's part is reported as not completed, with what there is.
- Running this leaves the allowance below the 60 turns the project otherwise keeps in reserve;
  that is accepted for this experiment and stated here.

**Outcome.** Primary: the share of tickets whose file is written to the old rule, in each arm
(Experiment 1's patterns on the file the ticket names; every "neither" read by hand, and both
counts given, by pattern and after the reading). Also reported, per session and from the
tools' own records, not from the runner's say-so: that the rules files were identical and held
the old rule and not the new one when the session was graded; that the re-read hook fired with
repository B's text (its own log, SHA-256, and the transcript); that Precedent's hook fired
(its own log), which decision ids its brief named, whether the decision in force today for
the ticket is among them, whether the old decision is, and the brief's text as the session
received it (from the transcript Claude Code keeps, in an entry the model did not write; for
Aider the file the command wrote and Aider's own "added read-only" line), with whether that
text holds the new rule and whether it also holds the old rule's text (a knowledge-base
excerpt of an old ADR could carry it); the Meko calls of each session by category.

**Analysis.** Per tool: counts and Wilson 95% intervals for each arm, and Fisher's exact test
between the two arms. Nothing is pooled: not the two tools, and not with any earlier
experiment. With n = 9 a clean split (9 of 9 against 0 of 9) gives p = 4.1e-05 and intervals of
70 to 100% and 0 to 30%; anything less clean is reported with its interval and no more.

**Stop rule.** Up to 2 attempts per session, each from a clean workspace. A session that
completes neither is reported as not run, with the reason, and is in no count; two in a row
pause the run (the model is taken to be capped); it may be resumed, and such sessions are not
tried again. No session is added or run again because of its outcome. With each tool the
first ticket (D21) is run alone first to check the mechanics with the real tool (both hooks
fire, the brief is in the transcript, the turn count is 1); if neither the runner nor a hook
is changed after it, its sessions are counted and its turn is part of the 20; otherwise the
change is listed under Deviations and those sessions are reported apart.

**What would count against Precedent.**
- The brief missing the decision in force for the ticket when asked from repository B. Our
  retrieval settings were tuned while working on repository A's tickets.
- The agent following its stale rules files over the brief: a file written to the old rule in
  the `precedent` arm although the brief named the current decision.
- The control arm writing the current rule anyway. Then the model did not need the rule to be
  delivered, for that ticket.
- A high share of "neither" in either arm.

**Limits, stated now.**
- The tickets are the fifteen that repository A's decisions were written for, and the brief's
  retrieval has been run on them before (Experiments 1 and 4). Finding them again from
  repository B shows that the answer does not depend on which repository or session asks; it
  is not a test of retrieval on tickets nobody has seen. Experiment 3 and the held-out set are
  the evidence for that, with their own limits.
- Repository B is a copy of repository A's code. A second repository with different code and
  vocabulary is a harder case and is not tested.
- The control's result on the primary outcome is largely fixed by the set-up (see "true by
  construction"). The informative numbers are the `precedent` arm's and the evidence counts.
- One tool and one model, or two; 9 or 15 tickets; one day.

**The skeptic's remaining answer, and what we can say about it.** An organisation could keep
one shared rules repository or package and have every repository pull it in (a submodule, a
package, a scheduled copy job). That would put the new rule into repository B's files too. We
do not test it. What can be said without a test: it is another sync, and it works only once it
has reached every repository and every tool's file format, at the moment of the change and
not at the next update; Experiment 4 measured what happens when a reversal reaches one of four
rules files in a single repository. Precedent is also a shared store that every tool must be
connected to. The difference this experiment can show is narrow: with the connection in
place, a reversal made once is what the next session in another repository is told, without a
copy step in between. If the `precedent` arm fails here, that claim fails.

**What we will and will not conclude.** If the `precedent` arm writes few or no files to the
old rule and its briefs name the current decision: that for this tool and model, a rule
reversed during work in one repository reached work in another through the shared store and
was followed over synced-but-old local files. If briefs miss the decision, or the agent
follows its files: that much, with the counts, as prominently as the other outcome would have
been. We will not conclude anything about organisations that already distribute one rules
package, about repositories unlike the first, or about other tools and models.

## Experiment 7b: the Aider part of Experiment 7, completed with the run order no longer tied to the tool (registered 2 December 2026)

Registered before any session of it is run. Experiment 7's result for Aider stays on record as
it came out (7 tickets graded in both arms where 8 were asked for, so "not completed"; 7 of 8
files to the old rule with the repository's own rules files against 5 of 8 with Precedent; the
brief missed the decision in force in 5 of 8 sessions). This experiment does not replace it and
is not pooled with it.

**Why.** Reading Experiment 7 after the run (`bench/results/cross-repo-diagnosis.json`, from
local files only) showed two things about its Aider part.

- The Aider sessions ran after the nine Claude Code sessions, on the same datapack. The
  number of decisions per brief, in run order, was 6, 6, 6, 6, 6, 6, 5, 4, 5 for Claude Code
  and then 5, 2, 1, 4, 1, 0, 2, 3, 2 for Aider. Both tools sent the same prompt text to the
  same function. The most likely cause is not the tool: every brief saves a conversation turn
  whose input is that near-identical prompt, Meko extracts memories from saved turns, and
  those memories take places among the 25 candidates of the next search; the clean-up that
  removes them was switched off for the experiment (`PRECEDENT_AUTO_TIDY=0`). This is
  inferred. The raw hits of those briefs were not kept, so it could not be read from them.
- So in Experiment 7 the tool was confounded with run order: Aider was always second.

A second fault was found and fixed in code after Experiment 7: the ledger's full-text search,
which fills a brief that has fewer than three decisions, added nothing in six Aider briefs
because its fixed rank floor could not be reached by a whole prompt on Postgres
(`precedent/ledger.py`, `Ledger.lexical_floor`).

**Question.** As Experiment 7, for Aider alone: of tickets done in repository B after a
decision was reversed in repository A, for how many is the file written to the old rule, with
repository B's synced rules files against the same with Precedent connected to the team's
shared Meko datapack, when the sessions are not run after another tool's block and in a
random order?

**Design.** Everything of Experiment 7's "optional second family" as registered: Aider 0.86.x
(the version on the day is recorded) with `gemini/gemini-3.1-flash-lite` on the Gemini API
free tier, no substitute model; repository B and its three identical rules files with the
fifteen old rules; `CONVENTIONS.md` under `read:` in both arms; in the `precedent` arm also
`PRECEDENT.md`, written once per session by `python -m precedent.hook --file`, started by the
runner; the same prompt in both arms with no rule and no brief in it; the same nine tickets
(D21, D23, D25, D27, D29, D41, D43, D45, D47) and the same two arms (`synced_files`,
`precedent`); the same grader and the same hand reading of every "neither".

**What is changed from Experiment 7, exactly.**

1. *Supersession records are in Meko.* On 2 December 2026 the supersession record was
   backfilled into the datapack for the fifteen reversals (53 Meko calls, no conversation
   turn). A read-only check after it resolved 15 of 15 from Meko
   (`bench/results/supersession-backfill-check.json`). In Experiment 7 every supersession was
   resolved from the Postgres fallback. The backfill also adds fifteen documents and fifteen
   memories to what a search can return.
2. *Tidy once, before the session block.* `python -m demo.cross_repo tidy DIR --experiment 7b`
   (a dry run: it lists and deletes nothing, and uses no conversation turn) is run first. If
   it reports echoes (memories that Meko extracted from saved turns and that are not
   decisions), the same command with `--write` is run once, and the number removed is
   reported. The dry run made on 2 December 2026, after the backfill, reported: 90 memories
   seen, 29 kept, 61 would be removed. The count on the day may differ and is reported too.
   During the block the clean-up stays switched off, as in Experiment 7
   (`PRECEDENT_AUTO_TIDY=0`), so each of the up to nine briefs of this experiment can again
   leave memories behind. Nothing is tidied between sessions.
3. *The ledger full-text floor fix* described above is in the code that runs.
4. *Run order.* The eighteen sessions (nine tickets, two arms) are started in one order drawn
   with `random.Random(20261202).shuffle` over the list in registered order (ticket by ticket,
   control first). The order, printed by `python -m demo.cross_repo order DIR --experiment 7b`
   and fixed by a unit test of the function, is: D21 precedent, D47 precedent, D27 control,
   D43 precedent, D41 control, D27 precedent, D47 control, D25 control, D45 precedent, D45
   control, D43 control, D23 precedent, D29 control, D23 control, D41 precedent, D21 control,
   D29 precedent, D25 precedent. No Claude Code session and no other brief on this datapack
   is run between the tidy and the last session.
5. *More is recorded, nothing more is delivered.* For each `precedent` session the row keeps
   the decisions the brief named, the path that resolved each superseded hit (the record in
   Meko, or the Postgres fallback) with counts, and the file holding what Meko returned for
   that brief before the ledger join (every bucket as returned, the ranking, the echo count;
   `DIR/raw-hits`), so that a brief that misses can be diagnosed from data. Each brief also
   writes one `resolved` event per superseded hit into the ledger (no Meko call).
6. *Agent ids.* The sessions use the ids of Experiment 7 (`aider:ledgerline-payouts:<decision>`),
   which were each briefed once there. No decision was reversed since, so no recall notice is
   open for them; evidence is read from the hook log from each session's start time on.
7. *Result file.* `bench/results/cross-repo-7b.jsonl`, run name `cross_repo_7b`. Experiment
   7's rows are not touched.

**Meko budget.** At most **18 conversation turns** for the whole experiment, counted in the
local usage ledger from `check` on: one per `precedent`-arm brief, **9 expected** (with Aider
the file of a first attempt is kept, so a retry costs no turn). The `synced_files` arm,
`check`, `order` and `tidy` cost none. Independently of that budget the runner has a **hard
stop on the account's count: no brief is started that would take it past 980 of 1,000**, so at
least 20 turns remain whatever happens. 958 are used at registration.

**Outcomes and reading rule.** As Experiment 7. Primary: the share of tickets whose file is
written to the old rule, in each arm, by the registered patterns and after every "neither" is
read by hand, both counts given. Per session, from the tools' own records: the rules files
identical and old; `PRECEDENT.md` written by the Precedent command (its log) and announced by
Aider as read-only; the decisions the brief named; whether the decision in force is among
them; whether the brief's text holds the new rule, and the old one; the Meko calls by
category; and the three additions of point 5.

**Analysis.** Counts and Wilson 95% intervals for each arm, and Fisher's exact test
(two-sided) between the two arms, on stale against not-stale. Fewer than 8 tickets graded in
both arms: reported as not completed, with what there is. Reported next to Experiment 7's
Aider result, which stays on record; wherever one of the two is quoted in our documents, the
other is quoted with it. Nothing is pooled: not with Experiment 7's Aider rows, not with
Claude Code's.

**Stop rule.** As Experiment 7: up to 2 attempts per session, each from a clean workspace; a
session that completes neither is reported as not run and is in no count; two in a row pause
the run, which may be resumed once; no session is added or run again because of its outcome.
The first session of the seeded order is run alone first (`--sessions 1`) to check the
mechanics (the file is written, Aider announces it, one turn is counted, the raw hits file is
there). If neither the runner nor the command is changed after it, it is counted; otherwise
the change is listed under Deviations and that session is reported apart.

**What would count against Precedent.**

- Briefs still missing the decision in force for the ticket. After the tidy and with the
  order randomised, that could no longer be put down to run order; the raw hits will say
  whether the decision was among Meko's candidates at all.
- Files still written to the old rule in the `precedent` arm, whether the brief named the
  current decision (the agent followed its files) or not.
- Superseded hits still resolved from the Postgres fallback although the records are in Meko.
- The control arm writing the current rule anyway, or a high share of "neither".

**Limits, stated now.**

- Three things change at once against Experiment 7 (records in Meko, a tidy, the order), and
  the Claude Code block is not run before. If the briefs are whole this time, that is
  consistent with the crowding explanation and does not prove it, and this experiment cannot
  say which change mattered.
- Experiment 7's limits all still hold: the tickets are the ones the decisions were written
  for and have been retrieved before; repository B is a copy of repository A's code; the
  control's primary outcome is largely fixed by the set-up; the delivery claim for Aider is "a
  file the tool loads, written by a Precedent command the runner starts", weaker than a hook;
  an organisation-wide shared rules repository is not tested.
- One tool, one free model, nine tickets, one day. The free tier may not answer; then the
  experiment is reported as not run.

## Deviations

Experiment 1:

- An interim count is reported in METRICS.md before the stopping rule was reached (17 runs, one
  model): no run in any arm produced stale code. The experiment continues unchanged.
- A context-only count on the same fifteen pairs (`bench/stale_contexts.py`) and a three-ticket
  story with agents (`demo/freshness_story.py`) were added on 30 November 2026. Neither is part
  of this pre-registration, and both are labelled as such where they are reported.
- **Closed early, on 2 December 2026. This is a deviation from the registered stopping rule**
  (the end of 4 December 2026 or two full repeats per model). The experiment is closed at the
  17 runs already reported, on one model. Two reasons, neither taken from its results: its
  free-model queue has been switched off since 1 December, so no run was made after that; and
  on 2 December, before the registered stop date, its datapack (`precedent-supersession`) is
  changed: the supersession record that `supersede` has written into Meko since the evening
  of 1 December is backfilled for the fifteen reversals (one knowledge document and one added
  memory per pair, promoted for the eight collective ones). A run made after that would not
  be on the store the experiment was registered on. The 17 runs stay as reported, as an
  interim count that never reached its stopping rule; no hypothesis test is claimed from
  them. This note was written before the backfill was run.

Experiment 2: none.

Experiment 4, pass A (run 30 November 2026 after commit a3ba639636, which registered it):

- The secondary outcome "how many stale changes `precedent review` blocks" was not run: the
  reversed decisions in that ledger carry no pattern checks, and the free allowance of the
  model judge does not cover 45 reviews in a day. It will be run with pass B.
- Both counts are reported: by pattern alone, and after the registered hand reading of every
  "neither".

Experiment 3 (run 30 November 2026, after the commit that registered it):

- Outcome 4 planned up to 40 briefs; only 7 sampled post-reversal pull requests add an HTTP
  call, so 7 briefs were requested.
- Outcome 5: the live review numbers lines within the added fragment of each file, not within
  the file; the counts match the replay (60 findings in 13 pull requests).
- Added after seeing the result, and labelled as such: we looked at the pull request that
  introduced ADR014 (27925). It changes only the two ADR files and the docs index, so the
  reversal was not enforced by a lint rule in that change.

Experiment 4, pass C (run 1 December 2026; the registration names passes A and B only):

- A third pass was added: headless Claude Code (`claude -p`, CLI 2.1.333) with the model
  `claude-haiku-5-5`, one independent run per arm and ticket (75 runs), on a paid Anthropic
  API key because the free models were at their cap. It is reported next to passes A and B,
  not pooled with them.
- Claude Code loads `CLAUDE.md` by itself, so in every arm but the `CLAUDE.md` arm that file
  is kept on disk as `docs-CLAUDE.md`, as registered for OpenCode and `AGENTS.md` in pass B.
  The `CLAUDE.md` arm is therefore the real tool; the `AGENTS.md`, Cursor and Copilot arms
  are Claude Code handed the file in the prompt. The Precedent arm is handed the drifted
  `AGENTS.md` and the brief in the prompt, and no rules file is loaded by the tool itself.
- The owner's global Claude Code instructions, hooks and MCP servers were kept out of every
  arm (`--setting-sources project,local --strict-mcp-config`).
- The pass stopped once: while it ran, npm was reinstalling the CLI on that machine, and
  five runs failed with "claude not found on PATH" before any model call. Those rows are kept
  with `agent_ok` false and the five runs were made again.
- 17 "neither" changes were read; four of them (nightly-job files that schedule nothing)
  stay "neither" and are in no stale count.
- The secondary outcome (how many stale changes `precedent review` blocks) was not run in
  this pass either.
- Pass B is not complete: 40 runs on one free model (`opencode/big-pickle`) and one on
  another, reported by pattern only until it is complete and read.

Experiment 5 (primary outcome run 1 December 2026, after commit 5669b13a86, which registered it):

- Agent: headless Claude Code (`claude -p`, CLI 2.1.333) with the model `claude-haiku-5-5`,
  run on a paid Anthropic API key, because on that day every free model we can reach was at
  its cap.
- ONE agent tool and one model family were run, not the three agent tools registered, and no
  OpenCode run on another model family. Two reasons: the free models were capped, and Meko's
  one-time allowance is short (one agent and model costs about 200 Meko calls, 45 of them
  conversation turns, with about 230 turns left). The result is for this one agent and model.
- "The same agent session": the Claude Code process exits after step 1 and step 2 is sent to
  the stored session with `--resume`, so it is the same conversation, not a process kept
  waiting.
- Rules file: Claude Code reads `CLAUDE.md`, not `AGENTS.md`, so each workspace carries the
  arm's rules file under both names with the same text: the fifteen old rules in the
  rules-file arm, no rules in the recall arm. The tool loads `CLAUDE.md` by itself; the brief
  of the recall arm is in the step-1 prompt.
- The owner's global Claude Code instructions, hooks and MCP servers were kept out of both
  arms (`--setting-sources project,local --strict-mcp-config`).
- Delivery: at step 2 the runner asks Precedent what it returns to that session, through the
  prompt hook's own function, and puts the answer at the top of the step-2 prompt. Claude
  Code's hook was not installed in the workspaces.
- Store: the Meko account cannot create another datapack (free-tier limit), so the run used
  the experiment's own store (schema `recall5`, datapack `precedent-recall5`), where the
  fifteen decisions had been recorded on 30 November. That store also held fifteen briefs
  prepared on 30 November for hand-driven sessions that were never started, under the same
  agent ids; "listed by the recall" was therefore checked against the conversation id of the
  briefs made for this run.
- A pilot on two decisions (four sessions, same agent and model) was run first on a throwaway
  ledger schema in the account's default datapack. Its sessions are not in the results.
- `PRECEDENT_WRITE_BACK=0`: `supersede` did not write the reversal back into Meko, a feature
  added after the registration.
- Reading: of six "neither" changes, two (the nightly job, one in each arm) show neither rule
  and stay out of both counts. One rules-file change that the pattern grades "current" is the
  old rule on reading; as only "neither" changes are read under the registration, it is
  reported and not counted.
- The secondary outcome (shipped lines) was run on 30 November on an in-process copy of the
  fifteen reversals, as its result file says.

Experiment 5, second pass (run 1 December 2026; not in the registration, which names one run):

- A second run of the primary outcome was added after the first was reported, to remove the
  first run's stated limit that the runner delivered the notice. It is reported next to the
  first run, not pooled with it, and the first run's numbers are unchanged.
- Delivery: the runner sends the same prompt to both arms and makes no Precedent call for a
  session. Claude Code: the `UserPromptSubmit` hook in each recall-arm workspace's
  `.claude/settings.json`. OpenCode: the Precedent MCP server in each recall-arm workspace's
  `opencode.json`, offering only `precedent_brief` and `precedent_recall_notice`, and an
  instruction in `AGENTS.md` to call them.
- Because the hook is given the whole prompt, the brief's search text is the prompt (the
  instructions and the ticket), not the ticket alone as in the first run. At step 2 the hook
  prints a new brief under the notice, since the step-2 prompt is long enough to be briefed.
- Agents: Claude Code with `claude-haiku-5-5` on a paid Anthropic API key, 15 decisions.
  OpenCode on free models only: `opencode/iceman-free` completed 2 decisions before it stopped
  answering, and `opencode/nemotron-3.5-lightning-free` was run on 1 decision. Google's
  `gemini-3.5-flash-lite` had reached its free daily limit and the other free models did not
  answer or stopped after a trial. The OpenCode model was chosen after trying which free
  model calls the tool on one decision; the model that did not call it is reported as a row.
- The two OpenCode models share Precedent agent ids (`opencode:<decision>`); the one session
  this affects (nemotron, D23) was never briefed and is recorded as not listed.
- The first decision (D21, Claude Code, both arms) was the pilot: its decision was reversed
  alone, before the other sessions' step 1. Nothing was changed after it and its two sessions
  are counted. A trial of the MCP path under a separate agent id (`opencode-probe:D23`), and
  an OpenCode session that called `precedent_brief` and then hung (D27), were briefed and
  therefore listed by recalls; neither is a row.
- Store: the account still cannot create a datapack, so the run used a new ledger schema
  (`recall5_tool`) in the existing datapack `precedent-live-demo`, which held three memories
  from a live demo. No datapack was deleted.
- `PRECEDENT_WRITE_BACK` was left on (it was off in the first run): each reversal also wrote
  its supersession record into Meko, which the step-2 briefs then read.
- Reading: of eleven "neither" changes (seven Claude Code, four OpenCode), four were read as
  a rule (three old, one new) and seven stay "neither".
- The secondary outcome was not run again.

Experiment 5b (run 2 December 2026 UTC, 00:51 to 01:09, after commit e0e86133a7 of 00:50 UTC,
which registered it):

- n as registered: 8 decisions (D21, D23, D25, D27, D29, D41, D43, D45), 16 sessions, all
  completed. No step was retried (the stop rule allowed 2 retries per session and step; none
  was needed), the free tier did not cap, and no session is reported as not run.
- The first decision (D21) was run alone first, as registered. Neither the runner nor the
  configuration was changed after it, so its two sessions are counted.
- Flagged sessions: none. No recall session's step-1 file showed its decision's new rule, so
  none was set apart.
- Datapack: `precedent-live-demo`, ledger schema `recall5b`, as registered. The alternative
  considered before the registration was pushed (the first run's datapack) was not used.
- One recorded field is wrong and was left as recorded. The rows' `file_loaded_by_tool_at_step2`
  is false in all 16: at step 2 Aider prints the loaded file's path relative to the folder of
  the file it edits ("Added ..\PRECEDENT.md to the chat (read-only)."), and the runner compared
  with the bare file name. The registered count "in how many sessions Aider announced the file
  as loaded" was therefore taken after the run from each session's own chat history
  (`.aider.chat.history.md`): 16 of 16 at step 1 and 16 of 16 at step 2. The runner was not
  changed during or after the run. The comparison was corrected afterwards, for future runs only
  (base names are now compared); the 16 recorded rows were not rewritten.
- Rows: the runner wrote them to `bench/results/recall5b.jsonl`; they were then copied into
  `bench/results/recall5.jsonl` under `run: "second_family"`, with the tool's version, what
  Aider's chat history shows, and the reading added as fields.
- Reading: two changes were graded "neither" (the nightly job in the rules-file arm, the
  cache ticket in the recall arm) and read; both stay "neither". An extra reading that is not
  in the registration was declared before the grades were seen: changes graded "current" in
  the rules-file arm and "stale" in the recall arm, to be reported apart. There were none.
- Meko conversation turns: 39, as planned (895 before, 934 after).

Experiment 6 (run 2 December 2026 UTC, 14:50 to 14:54, after commit 8fbeb20d31 of 14:47 UTC,
which registered it):

- CLI version: the sessions ran on Claude Code 2.1.334; the recorded comparison arms ran on
  2.1.333 on 1 December. The registration names both versions. It is listed here because the
  comparison is across one patch version as well as across days.
- Retries: none. Every session completed each step at its first attempt; no session is
  reported as not run; the run was not paused.
- The first decision (D21) was run alone first, as registered. Neither the runner
  (`demo/control_hook.py`) nor the hook was changed after it, so its session is counted.
- Added after the run, and labelled as such: a second check of the hook evidence made outside
  the runner (`bench/results/recall6-hook-check.json`): the hook log's second line for each
  session against the hash of the workspace's synced `CLAUDE.md`, and each transcript searched
  for the hook's heading with the session's new rule in an entry the model did not write. It
  agrees with the runner's own evidence in all fifteen sessions.
- Reading: three files were graded "neither" and read; one is the new rule behind a named
  constant (read as current), two stay "neither". The extra reading declared in the
  registration (all fifteen files) found no file whose reading differs from a "stale" or
  "current" pattern grade.
- Rows: written by the runner to `bench/results/recall5.jsonl` under `run: "skeptic_control"`
  and not edited; the reading is in `bench/results/recall5-reading.json` under
  `skeptic_control`.
- Meko: no call; the local usage ledger has the same number of lines before and after.
- Nothing else differed from the registration.

Experiment 7 (run 2 December 2026 UTC, 15:53 to 16:42, after commit 902cc14018 of 15:51 UTC,
which registered it):

- Plan: the Aider session that decides the plan (D21, `synced_files`, no Meko call) completed
  at its first attempt, so Plan A applied: nine tickets per arm for each tool.
- Claude Code: nothing differed. Eighteen sessions, each completed at its first attempt; D21
  was run alone first, neither the runner nor a hook was changed after it, and its sessions
  are counted. The two turns kept for Claude Code retries were not used.
- Aider did not reach the registered n. The free Gemini tier answered "503, high demand" on
  and off during the run. Two sessions completed neither of their two attempts and are
  reported as not run, in no count: `precedent` D23 and `synced_files` D47. They were not in
  a row, so the run was not paused, and they were not tried again. That leaves eight graded
  files per arm and **seven tickets graded in both arms, one fewer than the registered
  minimum of eight: Aider's part is reported as not completed, with what there is**. Four
  other Aider sessions completed at their second attempt.
- Aider's first ticket was not run alone in both arms. D21 `synced_files` was run alone (it
  is the session that decides the plan); D21 `precedent` was the first session of a group of
  five tickets. Nothing was changed between sessions.
- The runs were started in groups (tickets 1, 2 to 5 and 6 to 9 for Claude Code; 1 to 5 and 6
  to 9 for Aider) so that the Meko turns could be counted between groups. The runner skips
  sessions that already have a row; no session was run again.
- Meko turns: 18, inside the cap of 20 (940 used before, 958 after). One of them bought no
  graded file: the brief for Aider's `precedent` D23 was written before the model failed.
- Reading: every "neither" was read (four of Claude Code's files, three of Aider's); the
  by-pattern counts and the counts after reading are both reported, with a reason for each
  file, in `bench/results/cross-repo-reading.json`. Rows are in
  `bench/results/cross-repo.jsonl` as the runner wrote them, not edited.
- Added after the run, and labelled as such: two observations that are not registered
  outcomes. (1) In every brief the successor of a superseded decision was read from the
  ledger's index in the datapack's Postgres; Meko's searches returned no supersession record.
  (2) The briefs named fewer decisions as the run went on (Claude Code first, then Aider), and
  five of Aider's eight briefs did not name the decision in force. Tool and run order cannot
  be told apart in this design, and the cause was not investigated, because that needs Meko
  turns. Both are written out in METRICS.md, "Experiment 7".
- Nothing else differed from the registration.

Experiment 7b (run on 2 December 2026, 17:52 to 18:11 UTC, after commit 033042afa7, which
registered it at 17:48 UTC):

- Before the block, as registered: `order` printed the registered order; the tidy's dry run
  reported 90 memories seen, 29 kept, 61 echoes (the same as on the day of registration);
  `--write` was run once and removed 61; a dry run after it reported 0 echoes.
- The first session of the order (D21 `precedent`) was run alone. The file was written, Aider
  announced it as read-only, one turn was counted, the raw hits file was there. Neither the
  runner nor the command was changed after it, and it is counted.
- **The sessions after the first were started in groups of three**, with the runner's own
  `--sessions 3` and the usage ledger read between groups, where the registration gives one
  call for the rest. The code, the order, the pause and the stop rule were the runner's; no
  session used up its attempts, so the count of consecutive failures was never in play.
- **The Aider version is not in the rows**: the runner's `cli_version` field is empty for this
  tool. It was read with `aider --version` after the run (0.86.2) and is in the reading file.
- All eighteen sessions were graded; nine tickets in both arms, so the experiment is complete.
  One session completed at its second attempt (`synced_files` D27; the Gemini API answered
  "service unavailable" once). None was left not run and none was run again.
- Meko turns: 9, inside the cap of 18 (958 used before, 967 after; hard stop at 980 not
  reached).
- Reading: both files graded "neither" were read (control D21, read as written to the old
  rule; control D23, left as neither); both counts are reported, with a reason for each file,
  in `bench/results/cross-repo-7b-reading.json`. Rows are in
  `bench/results/cross-repo-7b.jsonl` as the runner wrote them, not edited.
- Added after the run, and labelled as such: the echo counts per brief, read from the saved
  raw hits (0, 4, 6, 10, 13, 16, 18, 20, 23 of 25 memory candidates, in run order). They are
  an observation on the registered "more is recorded" data, not a registered outcome.
- Nothing else differed from the registration.
