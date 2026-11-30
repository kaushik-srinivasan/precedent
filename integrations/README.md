# Connecting coding agents

Every agent connects to the same Meko datapack twice:

1. **Meko MCP** (`https://mcp.mekodata.ai/mcp`): the raw context tools (`context_search`,
   `memory_add`, `conversation_*`, ...). Installed by Meko's own installer:
   `npx @yugabytedb/meko-mcp@latest --client <claude-code|codex|cursor|opencode|kiro>`.
2. **Precedent MCP** (`precedent-mcp`, stdio): `precedent_brief`, `precedent_review`,
   `precedent_learn`, `precedent_stats`, which compose Meko with the Postgres decision ledger.

Set a distinct `PRECEDENT_AGENT_ID` per tool (`claude_code:<repo>`, `codex:<repo>`,
`cursor:<repo>`, `opencode:<repo>`). That identity is written on every memory, conversation
and ledger row, which is what makes cross-agent traces readable.

| Agent | Files here | How precedent reaches the model |
|---|---|---|
| Claude Code | `claude-code/` | `UserPromptSubmit` hook injects the brief; MCP tools; a skill |
| OpenCode | `opencode/` | MCP tools + an `AGENTS.md` instruction |
| Codex CLI | `codex/` | MCP tools + an `AGENTS.md` instruction |
| Cursor | `cursor/` | MCP tools + a project rule |
| Anything else | none needed | `precedent brief "<task>"` on the command line |

All four read `MEKO_API_KEY`, `MEKO_DATAPACK_ID` and the `AMP_*` ledger settings from the
environment or from the `.env` file in the directory the server starts in.
