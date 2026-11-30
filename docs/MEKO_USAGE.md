# How Precedent uses Meko

Meko is the only store Precedent has. There is no other database, vector index, object store or
trace collector: knowledge, memory, conversations, artifacts, traces and the relational ledger
all live in one datapack on Meko Cloud.

## Coverage

| Meko capability | MCP tools called | Where | What it is for |
|---|---|---|---|
| Datapack | `datapack_search`, `datapack_create`, `datapack_describe` | `cli.py: cmd_init, cmd_doctor` | One workspace for the project's standards, decisions and history |
| Projects | `project_list`, `project_create`, `project_describe`, `project_add_datapack` | `cli.py: cmd_init` | The datapack is filed under a project folder (`ledgerline / team-precedent`) |
| Knowledge base | `knowledgebase_upload_document` (presigned upload), `knowledgebase_search` | `meko.py: upload_knowledge`, `core.py: seed, _retrieve` | ADRs and org handbooks are indexed once and searched, never re-read |
| Memory | `memory_add`, `memory_update`, `memory_get_all`, `memory_delete_by_id` | `core.py: _add_memory, learn, promote, supersede, tidy` | One memory per decision, attributed to the agent that learned it; `tidy` removes ticket echoes |
| Collective memory (learnings) | `memory_promote` | `core.py: promote` | The maintainer's gate from "one agent learned it" to "team law" |
| Context search | `context_search` (with `prompt`) | `core.py: _retrieve` | One call across memory, knowledge and past conversations for every brief and review |
| Conversations | `conversation_create`, `conversation_add_message` (with `reasoning`, `plan`, `metadata`), `conversation_list` | `core.py: brief, review, learn, seed, trace_run, explain` | Every brief, review and decision is a stored thread; `precedent explain` links a decision back to the session that recorded it |
| Decision traces | `reasoning` + `plan` on each turn, nested tool spans via `conversation_id` | every call | The portal's decision-trace card shows which precedent was used and why |
| Token accounting | `track_token_usage` | `core.py: trace_run` | The coding agent's real prompt and output tokens, attached to the turn |
| Artifacts | `artifact_put` | `meko.py: put_artifact`, `core.py: review` | Review reports, content-addressed; the hash is kept in the ledger |
| Self-learning loop | `selflearning_status`, `selflearning_query_log`, `selflearning_verify` | `core.py: gaps, verify_gap` | Which agent searches fell short, and proof that added context fixed them |
| Postgres in the datapack (AMP) | `amp_core_budget`, `amp_cluster_list`, `amp_cluster_create`, `amp_compute_list`, then SQL over `psycopg` | `cli.py: cmd_init`, `ledger.py` | The decision ledger: supersession, scope, checks, findings, token ledger |
| Multiple agent connections | `agent_id` on every call | everywhere | `claude_code:ledgerline`, `opencode-deepseek:ledgerline`, `opencode-big:ledgerline`, `precedent:reviewer`, `maintainer` all read and write one datapack |

27 distinct Meko tools are called by the shipped code.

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

- A decision recorded from a Claude Code session was enforced by the review agent minutes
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

Free tier, one-time allowances. Counted by the local ledger at the end of the build, including
development, tuning probes, the story and the full benchmark:

| Meter | Used | Free allowance |
|---|---|---|
| context_searches | 61 | 1,000 |
| kb_searches | 53 | 1,000 |
| memory_searches | 2 | 1,000 |
| conversation_turns | 55 | 1,000 |
| memory_adds | 17 | 10,000 |
