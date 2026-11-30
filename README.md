# Precedent

**Case law for coding agents.** Teach a standard once, in any tool, and every coding agent on
the team finds it, follows it and is reviewed against it. Built on the
[Meko](https://mekodata.ai) context engine for
[ContextCon: Remember Everything](https://www.hackerearth.com/lp/challenges/contextcon)
(Theme 1, *One Memory, Every Coding Agent*).

![Architecture](docs/architecture.svg)

## The problem

Teams run Claude Code in the terminal, Cursor in the IDE and Codex or OpenCode in the
background. Each one starts from zero. Standards are copied into one rules file per tool and the
copies drift. A decision made in one agent's session never reaches the next agent, so the same
review comment gets written again.

## What Precedent does

Every agent connects to **one Meko datapack**. On top of it, Precedent adds a few verbs:

| Verb | What happens |
|---|---|
| `brief` | Before coding, the agent gets only the decisions that govern its task: about 390 tokens instead of a 25,300-token rules file. |
| `review` | A review agent checks the change against team memory and blocks it with the decision, the line, and the reason the decision exists. |
| `learn` | A decision made in one session (a review comment, an incident, a design call) becomes a Meko memory and a ledger row that every other agent's next brief includes. |
| `promote` / `supersede` | A maintainer turns a proposal into team law (Meko collective memory), or replaces a decision so that no agent is handed the old one again. |
| `gaps` | Meko's self-learning log shows what agents asked for and could not find, and proves a fix worked. |
| `tidy` | Keeps the datapack's memory to decisions by removing the ticket echoes Meko extracts from saved turns. |

The part that is new: a **decision ledger in the datapack's own Postgres** (Meko AMP) next to
Meko's semantic memory. Meko answers "what is relevant to this task". The ledger answers what a
vector index cannot: is this decision still law, what superseded it, how is it checked, and how
often does each agent break it. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and
[docs/MEKO_USAGE.md](docs/MEKO_USAGE.md).

## Measured

Feature tickets on a demo invoicing service, run headless by real coding agents (OpenCode with
two different models), under three ways of supplying team context: 5 tickets,
30 graded runs so far (ten tickets are defined; the free model allowance ran out).
Violations are counted by deterministic checks on the lines each agent added; token counts are
the agents' own.

| Model | Context arm | Runs | Decision checks violated | Runs with a violation | Hidden test passed | Context tokens | Prompt tokens per run | Seconds |
|---|---|---|---|---|---|---|---|---|
| big-pickle | No shared context | 5 | 2/18 (11%) | 2/5 | 5/5 | 0 | 127,263 | 69.6 |
| big-pickle | Stuffed rules file | 5 | 1/18 (6%) | 1/5 | 5/5 | 25,300 | 340,119 | 61.2 |
| big-pickle | Precedent + Meko | 5 | 0/18 (0%) | 0/5 | 5/5 | 390 | 177,145 | 63.9 |
| deepseek-v4.1-flash-free | No shared context | 5 | 3/18 (17%) | 2/5 | 5/5 | 0 | 91,114 | 24.5 |
| deepseek-v4.1-flash-free | Stuffed rules file | 5 | 1/18 (6%) | 1/5 | 5/5 | 25,300 | 359,490 | 32.8 |
| deepseek-v4.1-flash-free | Precedent + Meko | 5 | 0/18 (0%) | 0/5 | 5/5 | 390 | 105,071 | 22.9 |

- **No decision check failed with Precedent** (0 of 36), against 5 of 36 with no shared
  context and 2 of 36 with the whole rules file in the prompt. The rules file buried the
  pagination decision among 25,000 tokens: both models still broke it.
- **65x less shared context** per task than the rules file, and **2.5x fewer prompt tokens per
  run** (agent-reported, all steps). Against sending nothing, Precedent costs 29% more prompt
  tokens, because agents take more steps when they have decisions to satisfy.
- The sample is small (30 runs, 36 checks per arm): Fisher exact p = 0.05 against no context
  and p = 0.49 against the rules file. On violations alone this sample does not separate
  Precedent from stuffing; the token cost and the next result do.
- **When the team reverses a decision** (5 reversed decisions, 5 tickets, no agent in the
  loop): the stale rule reached the agent's context 5 of 5 times with the rules file, 4 of 5
  times with Meko's hits used as-is, and 0 of 5 times after the ledger join. The current rule
  was present every time.
- **Out-of-sample retrieval:** on ten held-out tickets the brief found 78% of the applicable
  decisions (86% on the tickets it was tuned on).
- **Learn once, apply everywhere, live:** a decision recorded from a Claude Code session was
  enforced by the review agent minutes later, then followed, unprompted, by an OpenCode agent
  on another model and by a fresh Claude Code agent. Transcript:
  [demo/transcripts/story.json](demo/transcripts/story.json).
- **Self-learning loop:** the first webhook search scored 0.21 (weak) in Meko's search log;
  after the decision was added, Meko's replay scored 0.83 (strong).

Method, raw data, caveats and what did not work: [docs/METRICS.md](docs/METRICS.md).
Charts: [docs/dashboard.html](docs/dashboard.html). Slides: [docs/presentation.pdf](docs/presentation.pdf).

## Try it in one minute (no account)

Python 3.10 or newer. No required dependencies.

```bash
git clone https://github.com/kaushik-srinivasan/precedent && cd precedent
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e .

precedent --offline seed demo/standards             # codify the demo project's standards
precedent --offline brief "Send a webhook to the merchant when an invoice is paid"
precedent --offline --agent claude_code:demo learn --title "Webhooks are HMAC-signed" \
    --rule "Every outgoing webhook carries an X-Ledgerline-Signature HMAC-SHA256 header." \
    --when "code sends a webhook" --require "X-Ledgerline-Signature" --trigger "webhook"
precedent --offline --agent opencode:demo brief "Send a webhook to the merchant when an invoice is paid"
precedent --offline stats
```

`--offline` swaps Meko for an in-process stand-in with a keyword scorer, so rankings are
illustrative. Everything else (ledger, checks, review, traces) is the real code path.

## Run it on Meko (about five minutes)

1. Create a free account at [cloud.mekodata.ai](https://cloud.mekodata.ai) and generate an API
   key under **Settings > API Keys**.
2. Install with the Postgres driver and write the key to `.env`:

   ```bash
   pip install -e ".[postgres,tokens]"
   cp .env.example .env            # then set MEKO_API_KEY=mko_tkn_...
   ```
3. Provision the datapack, its Postgres and a project, then seed the demo standards:

   ```bash
   precedent init --name my-team-memory --project my-team   # appends MEKO_DATAPACK_ID and AMP_* to .env
   precedent doctor
   precedent seed demo/standards
   precedent brief "Add a refunds endpoint"
   ```

   `init` creates an AMP cluster reachable only from your current IP. Use `--no-postgres` to
   keep the ledger in a local SQLite file instead.
4. Connect your coding agents: [integrations/](integrations/README.md) has ready files for
   Claude Code (prompt hook, MCP, skill), OpenCode, Codex and Cursor.

Free-tier quotas on Meko are one-time, so the client logs every metered call to
`.precedent/usage.jsonl` and `precedent doctor` prints the running totals.

## Review a change

```bash
precedent review --base path/to/main --head path/to/branch --ref PR-42 \
    --author claude_code:myrepo --strict        # exit code 2 when blocked
```

The report is stored in Meko as an artifact, the reasoning as a conversation turn with a
decision trace, and each finding as a row in the ledger.

[.github/workflows/precedent-review.yml](.github/workflows/precedent-review.yml) runs the same
review on every pull request and fails the job when a decision is broken. It is live on this
repository: [pull request #1](https://github.com/kaushik-srinivasan/precedent/pull/1) was
blocked for using `smtplib` against decision D16, then passed once the change went through
`ledgerline.mailer`. The runner cannot reach the datapack's Postgres (the endpoint only accepts
listed addresses), so CI loads `precedent-ledger.json`, written by
`precedent ledger export precedent-ledger.json`; retrieval, traces and the stored report still
go to Meko, with a Contributor's key.

## Reproduce the numbers

```bash
pip install -e ".[dev]"
python -m pytest                                              # 49 tests, no network
export OPENCODE_BIN=/path/to/opencode                         # free models, no key needed
python -m demo.story --model-a opencode/<model> --model-b opencode/<model>
python -m demo.teach D08:claude_code:ledgerline D11:opencode:ledgerline D15:opencode:ledgerline
python -m bench.run --model opencode/<model> --label main     # 30 runs per model
python -m bench.report --label main && python -m bench.dashboard --label main
```

## Repository map

```
precedent/        the package: meko client, ledger, checks, core, CLI, MCP server, prompt hook
integrations/     Claude Code, OpenCode, Codex, Cursor
demo/ledgerline/  the demo repository agents work on
demo/standards/   15 decisions (11 ADRs, 4 learned in sessions) and 20 org handbooks
demo/story.py     the live cross-agent run; demo/transcripts/story.json is what happened
bench/            10 tickets, 3 context arms, grader, report, dashboard, raw results
tests/            49 tests against the in-process fake and SQLite
docs/             ARCHITECTURE, MEKO_USAGE, METRICS, dashboard.html, architecture.svg
```

## Honest limits

- The demo repository is small. A capable model already infers most conventions from the code
  it can read, which is why the no-context arm is not a disaster. The decisions that still get
  broken are the ones code cannot express.
- Only 5 of the ten benchmark tickets have been run on both models; the free
  model allowance ran out. `bench.run` is resumable and fills the rest.
- Checks are regular expressions on added lines. A model judge (`--judge`) exists but was not
  part of the measurements.
- Retrieval was tuned once on the same ten tickets, so brief recall is an in-sample number.
- Sharing between people was tested with one invited teammate account (Contributor); see
  docs/MEKO_USAGE.md. Roles beyond Owner and Contributor were not exercised.
- Project history in the demo (incidents, PR numbers, org handbooks) is synthetic. The org
  handbooks were drafted by a model.

## Licence

Apache-2.0. Built with AI coding tools, as the hackathon allows.
