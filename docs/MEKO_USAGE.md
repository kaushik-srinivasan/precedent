# How Precedent uses Meko

With the AMP cluster configured, Meko is the only store; without it (offline, CI, tests, the live-demo workflow) the ledger is SQLite.
With it there is no other database, vector index, object store or trace collector: knowledge, memory, conversations,
artifacts, traces and the relational ledger all live in one datapack on Meko Cloud.

## Coverage

| Meko capability | MCP tools called | Where | What it is for |
|---|---|---|---|
| Datapack | `datapack_search`, `datapack_create`, `datapack_describe` | `cli.py: cmd_init, cmd_doctor` | One workspace for the project's standards, decisions and history |
| Projects | `project_list`, `project_create`, `project_describe`, `project_add_datapack` | `cli.py: cmd_init` | The datapack is filed under a project folder (`ledgerline / team-precedent`) |
| Knowledge base | `knowledgebase_upload_document` (presigned upload), `knowledgebase_search`, `knowledgebase_document_status`, `knowledgebase_delete_document` | `meko.py: upload_knowledge`, `core.py: seed, _retrieve, supersede, write_back`, `bench/write_back.py` | ADRs and org handbooks are indexed once and searched, never re-read; every reversal adds a supersession record document; `write-back --retire` can delete an old decision's documents |
| Memory | `memory_add`, `memory_update`, `memory_search`, `memory_get_all`, `memory_delete_by_id` | `core.py: _add_memory, learn, promote, supersede, tidy`, and the lookup of a supersession record by its id line | One memory per decision, attributed to the agent that learned it; one memory per reversal; `tidy` removes ticket echoes |
| Collective memory (learnings) | `memory_promote` | `core.py: promote` | The maintainer's gate from "one agent learned it" to "team law" |
| Context search | `context_search` (with `prompt`) | `core.py: _retrieve` | One call across memory, knowledge and past conversations for every brief and review |
| Conversations | `conversation_create`, `conversation_add_message` (with `reasoning`, `plan`, `metadata`), `conversation_list` | `core.py: brief, review, learn, seed, trace_run, explain` | Every brief, review and decision is a stored thread; `precedent explain` links a decision back to the session that recorded it |
| Decision traces | `reasoning` + `plan` on each turn, nested tool spans via `conversation_id` | every call | The portal's decision-trace card shows which precedent was used and why |
| Token accounting | `track_token_usage` | `core.py: trace_run` | The coding agent's real prompt and output tokens, attached to the turn |
| Artifacts | `artifact_put` | `meko.py: put_artifact`, `core.py: review` | Review reports, content-addressed; the hash is kept in the ledger |
| Self-learning loop | `selflearning_status`, `selflearning_query_log`, `selflearning_verify` | `core.py: gaps, verify_gap` | Which agent searches fell short, and proof that added context fixed them |
| Postgres in the datapack (AMP) | `amp_core_budget`, `amp_cluster_list`, `amp_cluster_create`, `amp_compute_list`, then SQL over `psycopg` | `cli.py: cmd_init`, `ledger.py` | The decision ledger: supersession, scope, checks, findings, token ledger |
| Multiple agent connections | `agent_id` on every call | everywhere | `agent:ledgerline`, `opencode-deepseek:ledgerline`, `opencode-big:ledgerline`, `aider:tool-a`, `agent:security-lead`, `precedent:reviewer`, `maintainer` all read and write one datapack |

30 distinct Meko tools are called by the shipped code (`tests/test_integrations.py` counts the
call sites and compares them with this table).

## Meko owns the supersession record

When a decision is reversed, `supersede` stores the record of the reversal in Meko: a knowledge
document titled "Supersession record: <old id> -> <new id>" (old rule, new rule, reason, who,
when), a memory with the same statement (promoted to collective memory when the old decision
was there), and the conversation turn that carries the reasoning. Meko does not let a promoted
memory be edited, so the record is added and nothing is rewritten. When `brief` or `review`
meets a hit on a superseded decision, it reads what replaced it from that record: first among
the hits Meko has just returned, then with one `knowledgebase_search` and one `memory_search`
for the record's exact id line. The ledger's `superseded_by` column is the fallback, and the
trace says which path answered; `precedent stats` counts both paths and `precedent explain`
prints them for one reversal.

What is true today: new reversals write the record into Meko (since the evening of 1 December
2026). Older ones have a record only where it was backfilled: on 2 December 2026 the fifteen
reversals of the datapack `precedent-supersession` were backfilled with
`precedent backfill-supersessions --write` (53 Meko calls: 15 conversations, 15 documents,
15 memories, 8 promotions; no conversation turn), and a read-only check then resolved 15 of 15
from Meko and 0 from the fallback
([supersession-backfill-check.json](../bench/results/supersession-backfill-check.json)).
Experiment 7 ran before the backfill and was resolved from the fallback throughout. Experiment
7b ran after it, with Aider in another repository: in Experiment 7b's nine briefs, 25 of 25 superseded hits were resolved from Meko's own record and 0 from the ledger fallback
(10 from a knowledge hit of the brief's own search, 8 from a memory hit of it, 7 by the lookup of the record's id line;
[cross-repo-7b-reading.json](../bench/results/cross-repo-7b-reading.json)). Reversals
in the other experiment and demo datapacks made before the record existed still have none
(`precedent-recall5`, `precedent-writeback`, `precedent-story`, `precedent-backstage`, and
part of `precedent-live-demo`); the list, read from the ledgers with no Meko call, what
Meko's Postgres does here, and the check on a real datapack are in
[DETAILS.md](DETAILS.md#meko-owns-the-supersession-record).

## Why not a synced rules file, and what Meko's Postgres does here

Known limit (Experiment 6b, pre-registered): in a same-day control with Aider and a free model, a rules file synced at once did as well as Precedent's recall on in-flight sessions: 1 of 8 vs 1 of 8 shipped the old rule (unsynced: 7 of 8).
So the case for Meko here is not "a synced file cannot reach a running session": in Experiment 6b one did. Design arguments, not measured by Experiment 6b: a synced file keeps no receipt of who was told; it does not re-check pull requests already open (pull request #6); it does not list the code already shipped under the old rule; and it has to be synced in every tool's own file.
What follows is what this build uses
Meko for beyond that, each true of this build and no wider:

1. **One memory when the rules files are not in sync.** A reversal recorded once reaches every tool's
   brief, whichever file somebody forgot (Experiment 4; [DETAILS.md](DETAILS.md#what-the-data-shows-precedent-on-meko-adds)).
   A synced file per tool needs every file synced and, for sessions in flight, a hook in every tool;
   Aider has no prompt hook (Experiment 5b delivered the notice through a file the tool loads).
2. **What Meko's memory gives.** One memory that tools from different vendors read and write (run for this
   project: Aider and OpenCode; Codex and Cursor have setup files only and were not run); a
   decision trace stored for every brief and every review; and collective memory as the human gate: a person
   promotes what every agent gets.
3. **What Meko's Postgres does here.** It holds the enforcement ledger. The decision ledger lives in the Meko
   datapack's own Postgres (in SQLite where the machine is not on the datapack's allow-list, as in CI). A
   review's block is decided by the checks stored in that ledger; recalls, findings, appeals and the audit
   trail are rows there, which is how the receipt can name the sessions that were told (none in the recorded case) and how an open pull
   request is checked again when a rule changes (pull request #6). Which rule replaced which is read
   from the supersession record in Meko's memory and knowledge base first, with the ledger's `superseded_by`
   column as the fallback. A reversal made before 1 December 2026 has no record in Meko (the record was
   added that day) unless it was backfilled, so the fallback answers for it: in Experiment 7 it answered
   for every supersession, because that datapack's fifteen reversals date from 30 November. They were
   backfilled on 2 December 2026, after the experiment (`precedent backfill-supersessions --write`), and a
   read-only check then resolved 15 of 15 from Meko. In the agent sessions that followed,
   in Experiment 7b's nine briefs, 25 of 25 superseded hits were resolved from Meko's own record and 0 from the ledger fallback.
   Other datapacks still hold older reversals without a
   record ([list](DETAILS.md#meko-owns-the-supersession-record)).

Which parts of the repository call Meko and which do not (the replay does not):
[DETAILS.md](DETAILS.md#what-calls-meko-and-what-does-not).

Where each is in the code: `precedent/ledger.py` (the tables; `Ledger.from_env` picks Postgres or SQLite),
`core.py: review` (it runs `checks.check_decision` for every decision in `ledger.decisions()`),
`core.py: recall` and `_file_appeal` (rows in `recalls`, `recall_items`, `appeals`, `events`), and
`core.py: _meko_supersession` and `_resolve_hit` (Meko first, ledger fallback).

## The recall

A reversal opens a recall. The ledger (in the datapack's Postgres) lists the sessions whose
brief carried the old decision, each with its Meko conversation, the open changes that break
the new decision and the merged lines written to the old one. A listed session is told on its
next prompt (a prompt hook, the `precedent_recall_notice` MCP tool, or a file the
tool loads), and `precedent recall <old id>` prints the receipt. Which sessions were briefed is
read from the ledger only; the briefs and reviews it points to are Meko conversations. On
GitHub the same re-review runs for open pull requests:
[pull request #6](https://github.com/kaushik-srinivasan/precedent/pull/6) went from green to
red on one unchanged commit ([evidence](../bench/results/pr6-evidence.json)).

## Datapacks

One datapack per body of work, all in one account, each with its own decisions and ledger
schema. These are the main ones the shipped code names:

| Datapack | Used by | What it holds |
|---|---|---|
| `precedent-ledgerline` | the benchmark, `demo/story.py` | The demo team's 15 decisions, 31 documents, and the first experiments |
| `precedent-story` | `demo/freshness_story.py` | The reversal story: three reversed decisions (K01 to K06) and the reviews that blocked the stale changes |
| `precedent-supersession` | `bench/stale.py`, `bench/supersession.py` | The reversed-decision test set |
| `precedent-scale` | `bench/scale.py` | The 20 to 200 decision scaling run |
| `precedent-backstage` | `bench/history.py` | Backstage's ADRs in merge order, with the reversal recorded at its place |
| `precedent-django-style` | `bench/realrepo.py` | Decisions proposed from Django's coding-style guide |
| `precedent-writeback` | `bench/write_back.py` | The write-back experiment |
| `precedent-live-demo` | `demo/live.py`, `demo/recall_tool.py` | The live run and Experiment 5b, each in its own ledger schema |

The AMP Postgres cluster `precedent-ledger` is shown on the Clusters page of the datapack `precedent-ledgerline`, and the ledgers are schemas in it: the live take, which ran on the datapack `precedent-live-demo`, wrote its ledger to the schema `demo_live` in that same cluster. That is why the video's cluster page names `precedent-ledgerline` while the take used `precedent-live-demo`.

## Blending Postgres with the context

The judging criteria ask for "blending the use of data infrastructure, Postgres inside the
context". This is the core of the design, not an add-on:

- **Retrieval is filtered by SQL.** Every Meko hit is resolved against `decisions`: superseded
  decisions are dropped or replaced by their successor before an agent sees them. A vector
  index alone keeps returning a decision the team has reversed.
- **SQL adds what similarity cannot find.** `hot_decisions` (two or more review findings) are
  added to briefs for the paths they govern, whether or not the task text resembles them.
- **Checks live with the decision.** The `ban` / `require` / `trigger` patterns the reviewer
  runs are columns of the same row that points at the Meko memory.
- **The metrics are queries.** Repeat-mistake rate per decision, pass rate per agent and
  tokens saved are `GROUP BY`s over `findings`, `reviews` and `briefs` (see
  `ledger.py: repeat_mistakes, agent_scorecard, token_summary`).
- **Joins go both ways.** `decisions.memory_id` points into Meko memory; a promoted memory's
  knowledge-base chunk carries `metadata_filters.memory_id`, which is how a brief maps it back
  to its ledger row.

## The self-learning loop, end to end

Observed on the live datapack during the demo run (`demo/transcripts/story.json`):

1. Before any webhook decision existed, an agent's `context_search` for *"Send a webhook to the
   merchant when an invoice is paid"* scored **0.21 (low, weak match)** in Meko's search log.
2. A decision about signed webhooks was recorded from another agent's session
   (`precedent learn`), and the feature was built and reviewed.
3. `precedent gaps --verify <log_id>` replayed the same search through
   `selflearning_verify`: **0.83 (high), outcome `improved`**.

The lift comes from both the new decision and the memories Meko extracted from the saved
turns; Precedent reports Meko's own before and after numbers and does not compute its own.

## Sharing and collaboration

- A decision recorded from a coding-agent session was enforced by the review agent minutes
  later and followed by an OpenCode session running a different model, with no prompt
  mentioning it (`demo/story.py`).
- One decision (`D15`) was recorded by an OpenCode session calling the `precedent_learn` MCP
  tool itself; the ledger row carries `created_by = opencode-deepseek:ledgerline`.
- Decisions were promoted to collective memory with `memory_promote`; two were left as
  proposals to show the review state.
- Sharing between people is shown with a second account in the next section.

## Two people, two accounts

`python -m demo.two_accounts` (transcript: `demo/transcripts/two_accounts.json`). A second Meko
account was invited to the datapack as a Contributor and accepted. With that account's own API
key:

1. Account A's agent recorded a decision (D16, email goes through the mailer).
2. The teammate's brief did not contain it. A private memory is searchable only by its
   author's account, exactly as Meko documents.
3. The teammate tried to promote it and Meko refused: `FORBIDDEN, only datapack owners and
   maintainers are allowed`. The human gate is enforced by Meko, not by convention.
4. Account A promoted it. The teammate's next brief still missed it, because a promoted memory
   is matched by keyword only (finding 1 below).
5. Two changes fixed that. `promote` now also publishes a one-page decision record to the
   knowledge base, which is embedded like any document. And when Meko returns fewer than three
   decisions, the brief is filled by Postgres full-text search over the ledger. After that the
   teammate's brief carried D16, and the webhook brief carried D12 from its published record.
6. The teammate's change that used `smtplib` was reviewed with the teammate's key and blocked,
   citing the decision account A's agent had recorded and why.

Both accounts use the same ledger: the datapack's Postgres is a team resource, visible to
every member.

## What we learned about Meko (feedback for the team)

These are behaviours measured on Meko Cloud (MCP server 3.2.4) between 29 and 30 November
2026. Each one shaped the design.

1. **A promoted memory stops being returned by `context_search` and `memory_search`.** After
   `memory_promote`, the memory becomes a knowledge-base chunk whose vector distance to
   near-identical queries is about 1.0, so the combined search's distance cutoff removes it.
   `knowledgebase_search` still returns it (keyword match, rerank about 0.07 to 0.10 for a
   paraphrase and 0.99 for the exact text) with `metadata_filters.memory_id`. Precedent
   therefore always runs both searches and treats a promoted-memory chunk as a direct hit.
   Without the ledger join, promoting a decision would have made agents stop following it.
2. **Memories extracted automatically from saved turns outrank deliberate ones.** Each stored
   brief turn becomes memories such as "User requests implementing a webhook...", which score
   higher for the next similar task than the decision memories do. Halfway through the
   benchmark this pushed all but four decisions out of the 25 memory candidates. Precedent now
   keeps only memories tied to a ledger decision, and `precedent tidy` (run automatically when
   more than half the candidates are echoes) deletes the echo memories; the turns themselves
   stay searchable as conversations. A per-conversation switch to skip extraction, or a
   metadata filter on `context_search`, would remove the need.
3. **Every tool needs a `conversation_id`**, including `datapack_list`. The client opens one
   lazily.
4. **Results arrive as JSON text encoded twice.** The client peels both layers.
5. **Free-tier quotas are one-time, not monthly**, so the client keeps a local call ledger
   (`.precedent/usage.jsonl`) and the test suite never touches the network.
6. **Task-shaped queries match rule-shaped memories weakly** (scores 0.3 to 0.5 for both
   relevant and irrelevant decisions). Adding an "Applies when ..." sentence to each decision
   memory raised the score of the right decision (for example 0.46 to 0.65 for the money
   decision on the late-fee ticket).

7. **Accepting an invitation.** The portal's Invitations card listed the invite once and then
   stopped showing it, while the invite stayed pending. It was accepted through
   `POST /api/v1/datapacks/invite-action` with the invited account's API key.

## Quota used

Free tier, one-time allowances. Counted by the local call ledger (`.precedent/usage.jsonl`) when
the documents were last generated, including development, tuning probes, the stories, the
benchmark and every experiment:

<!-- quota:start -->
| Meter | Used | Free allowance |
|---|---|---|
| context_searches | 598 | 1,000 |
| kb_searches | 694 | 1,000 |
| memory_searches | 55 | 1,000 |
| conversation_turns | 974 | 1,000 |
| memory_adds | 556 | 10,000 |

As of 2026-12-06 22:19 UTC, the ledger's last entry.
<!-- quota:end -->

**Running it live yourself.** A live re-run needs your own Meko key: the project's free Meko allowance is nearly used up. The replay, the offline demo and the tests need no key and make no Meko call.
