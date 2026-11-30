# Claude Code

1. Copy `mcp.json` to `<repo>/.mcp.json` (or run
   `claude mcp add precedent -- precedent-mcp`).
2. Merge `settings.json` into `<repo>/.claude/settings.json`. The `UserPromptSubmit` hook
   calls `precedent-hook`, which prints the brief for coding-shaped prompts; Claude Code adds
   that output to the model's context, so decisions are followed without being asked for.
3. Copy `skills/precedent/` to `<repo>/.claude/skills/precedent/` so Claude knows when to
   record and review.

The hook never blocks: if Meko is unreachable it prints nothing and exits 0.
