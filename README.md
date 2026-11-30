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
| `brief` | Before coding, the agent gets only the decisions that govern its task: about 400 tokens instead of a 25,000-token rules file. |
| `review` | A review agent checks the change against team memory and blocks it with the decision, the line, and the reason the decision exists. |
| `learn` | A decision made in one session (a review comment, an incident, a design call) becomes a Meko memory and a ledger row that every other agent's next brief includes. |
| `promote` / `supersede` | A maintainer turns a proposal into team law (Meko collective memory), or replaces a decision so that no agent is handed the old one again. |
| `explain` | One decision on one screen: what it says, which agent recorded it in which session, what it replaced, who broke it, and the Meko traces to open. |
| `gaps` | Meko's self-learning log shows what agents asked for and could not find, and proves a fix worked. |
| `tidy` | Keeps the datapack's memory to decisions by removing the ticket echoes Meko extracts from saved turns. |

The part that is new: a **decision ledger in the datapack's own Postgres** (Meko AMP) next to
Meko's semantic memory. Meko answers "what is relevant to this task". The ledger answers what a
vector index cannot: is this decision still law, what superseded it, how is it checked, and how
often does each agent break it. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and
[docs/MEKO_USAGE.md](docs/MEKO_USAGE.md).

## Measured

<!-- measured:start -->
**Team decisions that agents follow, that are enforced in review with the reason, and that stay current when the team changes its mind.**

120 graded runs of real coding agents (OpenCode driving 3 free models) on
feature tickets for a demo invoicing service, under three ways of supplying team context.
Violations are counted by deterministic checks on the lines each agent added; token counts are
the agents' own.

| Context given to the agent | Decision checks failed (all runs) | 95% interval | Prompt tokens per run | Stale rule reached the agent |
|---|---|---|---|---|
| No shared context | 14/145 (10%) | 6% to 16% | 233,096 | n/a |
| Full rules file | 0/145 (0%) | 0% to 3% | 446,267 | 5 of 5 |
| Precedent + Meko | 0/145 (0%) | 0% to 3% | 200,263 | 0 of 5 |

- **Against no shared context, Precedent wins on violations:** 14 of 145 decision checks failed
  without it, 0 of 145 with it (Fisher exact p < 0.001).
- **Against the full rules file, it does not win on violations** (0 of 145 against
  0 of 145, p = 1.00). A rules file holding every decision gets agents to comply just
  as well.
- **Its edge over the rules file is cost:** the rules file made agents read 2.2x the
  prompt tokens per run (95% interval 1.9x to 2.6x). Against sending nothing,
  Precedent costs 0.86x (0.71x to 1.03x).
- **And freshness:** after the team reversed five decisions, the stale rule reached the agent's
  context 5 of 5 times with the rules file, 4 of 5 with Meko's hits used
  as-is, and 0 of 5 after the ledger join (context only, no agent in the loop).
- **At scale** (20 to 200 decisions, pre-registered, context only): the brief stays near
  309 tokens while a one-line-per-decision rules file grows from 1,070 to
  9,096 tokens. The price is recall, which fell from 0.76 to 0.69.
- **One ticket, design to merge:** [pull request #2](https://github.com/kaushik-srinivasan/precedent/pull/2)
  was designed by a Claude Code agent from its brief, implemented by an OpenCode agent, blocked
  by the review check for an unsigned webhook, fixed and merged.
- **On a real repository:** five rules quoted from Django's own coding-style document were
  recorded as decisions, and the review agent read the 60 most recent commits on
  Django's main branch. It flagged 4 commits with 7 findings, each a
  literal match of a written rule that the project's linters do not enforce.
- **Out-of-sample retrieval:** on ten held-out tickets the brief found 0.78 of the
  applicable decisions (recall; 0.87 on benchmark tickets).
- **Learn once, apply everywhere, live:** a decision recorded from a Claude Code session was
  enforced by the review agent minutes later, then followed, unprompted, by an OpenCode agent
  on another model and by a fresh Claude Code agent. Transcript:
  [demo/transcripts/story.json](demo/transcripts/story.json).
- **Two people, two accounts:** a teammate's separate Meko account gets the decision in its
  brief and is blocked by it in review ([docs/MEKO_USAGE.md](docs/MEKO_USAGE.md)).
- **Self-learning loop:** the first webhook search scored 0.21 (weak) in Meko's search log;
  after the decision was added, Meko's replay scored 0.83 (strong).

The benchmark ran in two passes with two versions of the brief; the figures above pool them,
and [docs/METRICS.md](docs/METRICS.md) reports each separately, with the method, the raw data,
the caveats and what did not work.
Charts: [docs/dashboard.html](docs/dashboard.html). Slides: [docs/presentation.pdf](docs/presentation.pdf).

<!-- measured:end -->

Two further experiments are pre-registered in [docs/PREREG.md](docs/PREREG.md), pushed before
any run: whether agents write code that follows a *reversed* decision under an ADR-log rules
file, plain retrieval or Precedent (15 tickets, end to end), and how context size and brief
recall behave from 20 to 200 decisions. Results will be reported whatever they show.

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
