---
name: precedent
description: Team precedent for this repository, stored in the team's Meko datapack. Use before writing or changing code (get the decisions that apply), when a reviewer or the user states a rule the team should keep (record it), and before declaring a change ready (review it).
---

# Precedent

The team's standards and decisions are not in this repository. They live in a shared Meko
datapack that every coding agent on the team reads and writes.

- **Before you write code**, call `precedent_brief` with the task and the files you expect to
  touch. Treat the decisions it returns as binding and cite their IDs (for example "D05") in
  your summary. If the brief is already in your context (a hook adds it), do not call again.
- **When someone states a rule** ("we never do X", "always use Y", a review comment that
  should apply to future work), call `precedent_learn` with a short title, the rule in one or
  two sentences, and where it came from. Add a `ban` regex when the rule can be checked
  mechanically. It is stored as proposed; a maintainer promotes it.
- **Before you say a change is ready**, call `precedent_review` with the directory before and
  after the change. Fix every finding or explain to the user why the decision should be
  superseded.
- Never store secrets, and never record something the code already says.
