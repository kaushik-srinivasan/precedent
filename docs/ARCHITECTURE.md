# Architecture

![Architecture](architecture.svg)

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
| `precedent/core.py` | `seed`, `brief`, `review`, `learn`, `promote`, `supersede`, `gaps`, `trace_run`, `stats`. Each one composes Meko calls with ledger rows. |
| `precedent/checks.py` | Deterministic checks. Comments and docstrings are blanked, and only lines a change **added** are checked, so decisions are never enforced retroactively on legacy code. |
| `precedent/cli.py` | `precedent ...` for people, CI and any agent that can run a shell command. |
| `precedent/mcp_server.py` | `precedent-mcp`: the same operations as four MCP tools over stdio. |
| `precedent/hook.py` | `precedent-hook`: a Claude Code `UserPromptSubmit` hook that injects the brief. |
| `precedent/agents.py` | Headless runners for OpenCode and Claude Code that return each agent's own token usage. |
| `precedent/fake_meko.py` | In-process stand-in for Meko with the result shapes observed from Meko Cloud. Used by the tests and by `--offline`. |
| `bench/` | The benchmark: ten tickets, three context arms, deterministic grading, a report and a dashboard. |
| `demo/` | `ledgerline` (the demo repository), `standards/` (15 decisions, 11 ADRs, 20 org documents), `story.py` (the live cross-agent run). |

## Data model

### In Meko

| Meko surface | What Precedent stores there |
|---|---|
| Knowledge base | ADRs and org handbooks (31 Markdown files in the demo, 24.6k tokens) |
| Memory | One memory per decision: `Decision D05 (active): <title>. <rule> Applies when <situations>. Applies to: <globs>.` with `metadata.decision_id` |
| Collective memory | The same memory after a maintainer runs `precedent promote` (`memory_promote`) |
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
`active`. `supersede` records a new decision, points the old row at it, and rewrites the old
memory to say it is no longer in force.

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
- Review works on two directory trees. Wiring it to a Git host is a thin wrapper
  (`git worktree` for base and head) that is not included.
- Sharing between people was exercised with one invited Contributor account
  (`demo/two_accounts.py`). Maintainer and Viewer roles were not.
