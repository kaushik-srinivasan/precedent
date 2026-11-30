## Team precedent (Meko)

This team's standards and decisions live in a shared Meko datapack, not in this file.

- Before writing or changing code, call the `precedent_brief` tool with the task. The decisions
  it returns are binding; cite their IDs in your summary.
- When a reviewer or the user states a rule the team should keep, call `precedent_learn`.
- Before you call a change done, call `precedent_review` and fix what it finds.

Recall notices: when a decision you were briefed with is later reversed, the next
`precedent_brief` result starts with a `## Recall notice` section; `precedent_recall_notice`
returns the same notice at any time, so call it when you resume earlier work. Check the work
you did under the old rule. The notice stops once `precedent_review` passes for your change,
or when you call `precedent_recall_ack`.
