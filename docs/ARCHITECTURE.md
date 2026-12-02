# Architecture

![Architecture](architecture.svg)

What each part of Meko holds and which verb reads or writes it, in one picture:
[Meko is the brain](meko-brain.svg).

![Meko is the brain: the datapack in the centre, nine parts, and what reads or writes each](meko-brain.svg)

## The idea in one paragraph

Coding agents forget, and a rules file per tool drifts. Meko gives every agent one shared,
searchable context. Precedent adds the part a context engine does not have on its own: a
**decision ledger** in the datapack's Postgres that knows which decisions are law today, where
they apply, how to check them, and how often each agent breaks them. Meko answers "what is
relevant to this task"; the ledger answers "is it still in force, and is this change breaking
it".

## Components

| Module | Role |
|---|---|
| `precedent/meko.py` | Dependency-free MCP client (streamable HTTP, JSON-RPC) for Meko Cloud or local Meko. Appends every call to a local usage ledger so one-time Free-tier quotas are never drained by accident. |
| `precedent/ledger.py` | The decision ledger. Postgres through `psycopg` when `AMP_*` is configured (a Meko AMP cluster inside the datapack), SQLite otherwise. One SQL subset serves both. |
| `precedent/core.py` | `seed`, `brief`, `review`, `learn`, `promote`, `publish`, `supersede`, `write_back`, `supersessions`, `recall` (with `recall_notice` and `recall_ack`), `appeal` and `amend`, `explain`, `gaps`, `tidy`, `trace_run`, `stats`. Each one composes Meko calls with ledger rows. |
| `precedent/checks.py` | Deterministic checks. Comments and docstrings are blanked, and only lines a change **added** are checked, so decisions are never enforced retroactively on legacy code. |
| `precedent/cli.py` | `precedent ...` for people, CI and any agent that can run a shell command. |
| `precedent/mcp_server.py` | `precedent-mcp`: eight MCP tools over stdio (`precedent_brief`, `precedent_review`, `precedent_appeal`, `precedent_learn`, `precedent_explain`, `precedent_recall_notice`, `precedent_recall_ack`, `precedent_stats`). |
| `precedent/hook.py` | `precedent-hook`: a Claude Code `UserPromptSubmit` hook that injects the brief and, after a reversal, the recall notice for that session. |
| `precedent/replay.py` | `precedent replay`: loads a recorded case into the stand-in and an in-memory ledger and runs the real `review`, `explain` and `recall` on it, with no key and no network. |
| `precedent/bootstrap.py` | `precedent bootstrap`: proposes decisions from a repository's ADRs, guides and review comments. |
| `precedent/agents.py` | Headless runners for OpenCode, Claude Code and Aider that return each agent's own token usage. |
| `precedent/fake_meko.py` | In-process stand-in for Meko with the result shapes observed from Meko Cloud. Used by the tests and by `--offline`. |
| `bench/` | The benchmark (ten tickets, three context arms, deterministic grading, a report and a dashboard), the pre-registered experiments, the generated pages, and `claims.py`, the one source of every number said in the README, the video and the deck. |
| `demo/` | `ledgerline` (the demo repository), `standards/` (15 decisions, 11 ADRs, 20 org documents), `story.py` (the live cross-agent run), `freshness_story.py` (the reversal story), `recall_story.py` and `recall_tool.py` (Experiment 5 and 5b), `live.py` (the one-minute live run), `replay.py`. |
| `.github/workflows/` | `precedent-review` checks a pull request against the ledger snapshot; `precedent-recall` re-reviews every open pull request when the snapshot changes on `main` and posts a commit status on each. |
| `tests/` | 245 tests, all offline: the in-process stand-in for Meko and SQLite. |

## Data model

### In Meko

| Meko surface | What Precedent stores there |
|---|---|
| Knowledge base | ADRs and org handbooks (31 Markdown files in the demo, 24.6k tokens) |
| Memory | One memory per decision: `Decision D05 (active): <title>. <rule> Applies when <situations>. Applies to: <globs>.` with `metadata.decision_id` |
| Collective memory | The same memory after a maintainer runs `precedent promote` (`memory_promote`) |
| Supersession record | Written by `supersede`: a knowledge document "Supersession record: <old id> -> <new id>" (old rule, new rule, reason, who, when), a memory with the same statement (promoted when the old decision was in collective memory), and the conversation turn with the reasoning. `brief` and `review` read "what replaced it" from this record first; the ledger column is the fallback, and the trace says which answered. Reversals made before the record was added (1 December 2026) have none unless backfilled, so the ledger answers for them, as it did for every supersession in Experiment 7. `precedent backfill-supersessions --write` wrote the fifteen of the datapack `precedent-supersession` on 2 December 2026 (15 of 15 then resolved from Meko in a read-only check; in Experiment 7b's nine briefs, 25 of 25 superseded hits were resolved from Meko's own record and 0 from the ledger fallback); older reversals in the other experiment datapacks still have none ([list](DETAILS.md#meko-owns-the-supersession-record)). `precedent stats` counts how many superseded hits were resolved from Meko and how many from the fallback |
| Conversations | One per brief, review, decision and seed. Each turn carries `reasoning` (why these decisions) and a `plan`, which is what the portal's decision-trace card shows |
| Token usage | `track_token_usage` with the coding agent's real prompt and output tokens, attached to the turn |
| Artifacts | Every review report, content-addressed; the hash is kept in the ledger |
| Self-learning | Every brief is a `context_search`, so Meko's search log, quality bands and to-dos fill up as agents work; `precedent gaps --verify` replays a weak search after context was added |

### In the datapack's Postgres (Meko AMP)

```
decisions(id, title, rule, source, status, superseded_by, scope, ban, require, trigger_rx,
          applies_when, origin, memory_id, kb_doc, created_by, collective, created_at)
briefs   (id, task, agent, conversation_id, decision_ids, match_quality,
          context_tokens, baseline_tokens, created_at)
reviews  (id, change_ref, agent, author_agent, verdict, n_findings, artifact_hash,
          conversation_id, context_tokens, created_at)
findings (id, review_id, decision_id, author_agent, kind, file, line, snippet,
          surfaced_by, created_at)
events   (id, kind, ref, agent, detail, created_at)        -- learned, promoted, superseded
meta     (key, value)                                      -- e.g. baseline_tokens
recalls      -- one row per reversal: the old and the new decision, who reversed it, when
recall_items -- one row per piece of work under the old rule: a briefed session (told, acknowledged),
             -- an open change, or a merged line
appeals      -- a blocked agent's written reason against a decision, and what became of it
```

`decisions.memory_id` and `reviews.conversation_id` / `artifact_hash` are the joins back into
Meko.

## Flows

### brief (before an agent writes code)

1. `conversation_create` for the brief.
2. `context_search` (25 candidates, with the original task as `prompt`) and
   `knowledgebase_search` (10 passages).
3. Map hits to decision ids: memory metadata, `Decision ID:` in ADR passages, or the
   `memory_id` of a promoted memory. Rank by Meko's memory score; a knowledge passage with a
   rerank score of 0.3 or more lifts its decision; a promoted memory is a direct hit.
4. **Ledger join.** Follow `superseded_by` chains to the decision that is law today, drop
   anything superseded without a successor, and add up to two "repeat offender" decisions
   (two or more review findings) whose scope covers the files in play.
5. Return the top six as Markdown, write the turn (`reasoning`, `plan`, decision ids, tokens)
   to the conversation, and insert a `briefs` row with tokens sent and tokens if stuffed.

### review (before a change merges)

1. Diff two trees; keep only added lines, with comments and docstrings blanked.
2. Per changed file, retrieve precedent from Meko as above (these are the citations).
3. Run every active decision's `ban` patterns, and its `require` patterns when its `trigger`
   matches the code or the path. Optionally ask a model about retrieved decisions that have no
   mechanical check (`--judge`).
4. Verdict `block` or `pass`. The report goes to Meko as an artifact, the reasoning as a
   conversation turn, the findings into Postgres with the author agent.

### learn, promote, supersede

`learn` writes a memory (attributed to the agent that learned it) and a `proposed` ledger row;
the next brief from any agent already includes it, marked `[proposed]`. `promote` is the human
gate: `memory_promote` moves the memory to collective memory and the ledger row becomes
`active`. `supersede` records a new decision, points the old row at it, and stores the
supersession record in Meko (a knowledge document, a memory, and the conversation turn). Meko
does not let a promoted memory be edited, so the record is added and nothing is rewritten; an
old memory that was never promoted is reworded to say it is no longer in force. Details and
what still comes from Postgres: [DETAILS.md](DETAILS.md#meko-owns-the-supersession-record).

### recall (after a reversal)

1. `supersede` opens a recall: the ledger lists the sessions whose brief carried the old
   decision, the open changes that break the new one, and the merged lines written to the old
   one (`recalls`, `recall_items`).
2. A session that was told the old rule gets a notice on its next prompt: through the Claude
   Code prompt hook, through the `precedent_recall_notice` MCP tool, or through a file the tool
   loads (Aider). `precedent_recall_ack` or `precedent recall-ack` closes it.
3. On GitHub, the `precedent-recall` workflow runs when the ledger snapshot changes on `main`,
   re-reviews every open pull request and posts a commit status on each head commit; a pull
   request that now breaks a decision turns red with no new commit.
4. `precedent recall <old id>` prints the receipt: who reversed the rule, who was told, what was
   stopped. Which sessions were briefed is read from the ledger only.

### appeal, amend

A blocked agent can appeal a decision with a written reason (`precedent appeal`, or the
`precedent_appeal` MCP tool). After three open appeals on one decision Precedent proposes an
amendment, which a maintainer accepts or rejects with `precedent amend`.

### tidy

Meko extracts memories from every saved turn. In a decision store those are echoes of tickets,
and they outrank the decisions on the next similar task. `tidy` pages through `memory_get_all`
and deletes every memory that is neither referenced by the ledger nor worded as a decision.
`brief` runs it automatically when more than half of its memory candidates are echoes.

### gaps

`selflearning_status` and `selflearning_query_log` show which agent searches came back weak.
After a decision or document is added, `selflearning_verify` replays the search and reports
before and after.

## Design decisions

- **Postgres beside the vector index, not instead of it.** Supersession, scope, checks and
  repeat-offender counts are relational facts. Putting them in the datapack's own Postgres
  keeps one governed store and makes the metrics plain SQL.
- **Only added lines.** A decision made today must not fail a review because of code written
  last year. This is also why the legacy module in the demo repository does not trip the
  reviewer.
- **Proposed before active.** Anything an agent learns is visible to every agent at once, but
  becomes team law only when a maintainer promotes it. That mirrors Meko's own private to
  collective promotion flow.
- **No SDK, no framework.** The package has no required dependencies. `psycopg` is needed only
  for the Postgres ledger and `tiktoken` only for exact context-size counts.
- **Agent identity everywhere.** `claude_code:<repo>`, `opencode:<repo>` and so on are written
  to memories, conversations and ledger rows, so a trace always says which tool acted.

## Limits

- Deterministic checks are regular expressions on added lines. They are precise for the
  decisions in the demo, but a decision that needs data-flow understanding needs the model
  judge or a real linter rule.
- Review works on two directory trees. On GitHub the two workflows in `.github/workflows/`
  check out base and head with `git worktree`; no other Git host is wired.
- The recall reaches a session through that tool's own channel (a prompt hook, an MCP tool, or
  a loaded file). A tool with none of these is told only by its next brief.
- Sharing between people was exercised with one invited Contributor account
  (`demo/two_accounts.py`). Maintainer and Viewer roles were not.
