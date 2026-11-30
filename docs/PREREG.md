# Pre-registration: reversed decisions and scale

Written and pushed on 30 November 2026, before any run of either experiment below. The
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

## Deviations

None yet.
