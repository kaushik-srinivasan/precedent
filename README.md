# Precedent

**When your team changes a rule, your AI coding agents find out.** Old rules stop reaching
them, and code written to an old rule is stopped in review, with the reason.

**45 of 60 â†’ 0 of 15.** When four coding tools each read their own rules file, agents wrote code to
a rule the team had already reversed on 45 of 60 tickets; with Precedent, on 0 of 15
(pre-registered; details and caveats below).

Teams keep a rules file for each coding tool: `AGENTS.md`, `CLAUDE.md`, `.cursorrules`, Copilot
instructions. A rule changes, one file gets updated, and agents on the other tools keep following
the old rule. Precedent keeps the team's decisions in one shared memory on
[Meko](https://mekodata.ai) with a ledger that knows which decision replaced which, briefs every
agent from it, and reviews every change against it.

- **Try it, nothing to install:** https://kaushik-srinivasan.github.io/precedent/
- **A real pull request, blocked for following a reversed rule, then fixed and merged:**
  [pull request #3](https://github.com/kaushik-srinivasan/precedent/pull/3)
- **A rule changed while a pull request was open:** [pull request #6](https://github.com/kaushik-srinivasan/precedent/pull/6)
  had passed review; the team then reversed the temporary-file rule, and the pull request turned
  red with no new commit. `precedent-recall` is a required check on `main`, so nobody but a repository administrator can merge it
  until it follows the new rule. The receipt for the person who changed a rule:
  https://kaushik-srinivasan.github.io/precedent/recall.html
- **Run it live on your own Meko datapack, about a minute:** `python -m demo.live`
  ([a live run on GitHub Actions](https://github.com/kaushik-srinivasan/precedent/actions/runs/46483511652))
- **Any decision explained in plain words:** https://kaushik-srinivasan.github.io/precedent/explain.html
- **Every blocked change with its whole trail:** https://kaushik-srinivasan.github.io/precedent/trace.html
- **Results dashboard:** https://kaushik-srinivasan.github.io/precedent/dashboard.html
- **Video script:** [VIDEO_SCRIPT.md](VIDEO_SCRIPT.md) Â· **Method and raw numbers:** [docs/METRICS.md](docs/METRICS.md)

Built for [ContextCon: Remember Everything](https://www.hackerearth.com/lp/challenges/contextcon),
Theme 1, *One Memory, Every Coding Agent*.

## Three results

<!-- measured:start -->
| | Without Precedent | With Precedent |
|---|---|---|
| **Tickets where the agent wrote code to a rule the team had reversed** (four tools, one rules file each, each reversal written into one file) | 45 of 60 (75%) | **0 of 15** |
| **Team decisions broken by agents** (120 graded runs, 3 free models) | 14 of 145 with no shared context | **0 of 145** (p < 0.001) |
| **Prompt tokens per run, for the same compliance** | 2.2x with a complete rules file | **1x** |

- **Rules files drift; the ledger does not.** A team uses four coding tools, each with its own
  rules file. Fifteen decisions are reversed and each reversal is written into one of the four
  files, as happens when whoever made the change updates the file of the tool they use.
  Agents handed their tool's file wrote code to a reversed rule on 45 of 60
  tickets: every ticket whose rule was stale in their own file, although the updated rule was
  in another file in the same repository and the agents noticed the contradiction. The agent
  that also got a Precedent brief wrote to the current rule on 15 of 15,
  with the same stale `AGENTS.md` in front of it (pre-registered; Fisher exact p < 0.001;
  Claude Code sessions, the free-model pass is running).
- **The stale rule never reaches the agent.** 15 decisions were reversed. The old rule was still in what the
  agent was handed 15 times out of 15 with a rules file, 12 of 15 with
  Meko's hits used as they come, and 0 of 15 with Precedent, which resolves every hit
  against the ledger. With agents in the loop, on three reversed decisions, the agent working
  from the repository's rules file wrote the old rule 3 times out of 3 and the agent working
  from a Precedent brief never did; `precedent review` then blocked the stale changes with the
  decision and the reason.
- **Agents follow team decisions.** With no shared context, agents broke 14 of 145 applicable
  decisions; with Precedent, 0 of 145 (Fisher exact p < 0.001).
- **It costs less context.** A complete rules file made agents read 2.2x the prompt
  tokens per run (95% interval 1.9x to 2.6x) for the same compliance, and from 20 to
  200 decisions it grows from 1,070 to 9,096 tokens while the brief stays near
  309.
- **Review is patterns plus a model judge.** Regular-expression checks flagged 60 lines in
  Backstage's merged pull requests, of which one was a real break. A free-tier model judge
  (`precedent review --judge`) waived 55 of the 59 false alarms, each with a
  written reason, and kept the real one. On the benchmark's own violations it kept
  15 of 16; the one it waived is a line our regrade had already found to be
  a grader error. It also caught a stale timeout hidden behind a named constant that the
  pattern had passed.
- **One ticket, design to merge:** [pull request #2](https://github.com/kaushik-srinivasan/precedent/pull/2)
  was designed by a Claude Code agent from its brief, implemented by an OpenCode agent, blocked
  by the review check for an unsigned webhook, fixed and merged.
- **Two people, two accounts:** a teammate's separate Meko account gets the decision in its
  brief and is blocked by it in review ([docs/MEKO_USAGE.md](docs/MEKO_USAGE.md)).
- **Learn once, apply everywhere:** a decision recorded from a Claude Code session was enforced
  by the review agent minutes later, then followed, unprompted, by an OpenCode agent on another
  model ([transcript](demo/transcripts/story.json)).
- **Meko's self-learning loop:** the first webhook search scored 0.21 (weak) in Meko's search
  log; after the decision was added, Meko's replay scored 0.83 (strong).

Method, raw data and every caveat: [docs/METRICS.md](docs/METRICS.md). Where Precedent ties or
came back null is listed under [Honest limits](#honest-limits).
<!-- measured:end -->

## The story in one screen

The team stored API keys as SHA-256 hashes, then a security review reversed that: keys are now
hashed with scrypt. The repository's rules file still says SHA-256. An agent working from the
rules file writes SHA-256. `precedent review` stops it:

```
$ precedent review --base main --head api-keys --ref keys-rules-file
- Verdict: BLOCK
## K02 API keys are stored with scrypt
ledgerline/keys.py:10    return hashlib.sha256(key.encode("utf-8")).hexdigest()
Rule: Hash merchant API keys with hashlib.scrypt and a per-key salt. Plain SHA-256 is too fast
      to resist offline guessing and must not be used for keys.
Why it exists: Security review after the partner penetration test: SHA-256 hashes of keys can
               be guessed offline at billions of tries per second. Reverses K01.

$ precedent explain K02
Status       ACTIVE
Replaces     K01
Broken by    claude_code:rules-file: 1 finding(s) in 1 review(s)
In briefs    6 brief(s) carried it
```

A second agent, given a Precedent brief for the same ticket, was handed K02 and not K01, wrote
scrypt, and passed. The same two changes are
[pull request #3](https://github.com/kaushik-srinivasan/precedent/pull/3) on this repository:
the review check failed on the first commit, passed on the second, and the pull request was
merged. This ran for real on three reversed decisions with two coding agents
([demo/freshness_story.py](demo/freshness_story.py), transcript in
[demo/transcripts/freshness.json](demo/transcripts/freshness.json)); the
[guided demo](https://kaushik-srinivasan.github.io/precedent/) replays it.

![Architecture](docs/architecture.svg)

## Why teams need it

Teams run Claude Code in the terminal, Cursor in the IDE and Codex or OpenCode in the
background. Each one starts from zero. Standards are copied into one rules file per tool and the
copies drift. A decision made in one agent's session never reaches the next agent, so the same
review comment gets written again.

## What Precedent does

Every agent connects to **one Meko datapack**. On top of it, Precedent adds a few verbs:

| Verb | What happens |
|---|---|
| `review` | A review agent checks the change against team memory and blocks it with the decision, the line, and the reason the decision exists. Runs locally, as an MCP tool, or as a GitHub Action. |
| `recall` | When a decision is reversed, finds the work already done under the old rule: the agent sessions that were briefed with it (they get a recall notice on their next brief), the open changes that now break the new rule, and the lines already on the main branch. `supersede` issues it; the receipt is written in plain words and stored in Meko. Experiment 5 in [PREREG.md](docs/PREREG.md) will measure it; no result yet. |
| `appeal` / `amend` | A blocked agent can appeal a decision with a reason, and each line the model judge waives counts as one. After three open appeals Precedent proposes an amendment for a maintainer to accept or reject. Replayed offline on Backstage's recorded lines: 55 appeals under one ADR, the amendment proposed at the third. |
| `write-back` | On a reversal, also corrects Meko itself: rewrites the old memory, uploads a superseding document, can retire the old ones. |
| `bootstrap` | Proposes decisions from what a repository already has: ADRs (with their supersession links), CONTRIBUTING and style guides, and review comments. On Django's style guide it proposed 21 rules; of 100 recent Django review comments only 2 passed the rule filter, and neither was a team rule. |
| `brief` | Before coding, the agent gets only the decisions that govern its task: about 400 tokens instead of a 25,000-token rules file. |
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

## How Precedent uses each part of Meko

| Meko context part | Where in Precedent | What it does here | Measured |
|---|---|---|---|
| Knowledge base | `precedent seed`, `bootstrap`, `promote` (`core.py`, `bootstrap.py`) | ADRs, handbooks and one-page decision records, searched instead of re-read | 31 documents, 24,614 tokens indexed once; briefs average about 390 tokens |
| Memory | `precedent learn` (`core.py: learn`) | One memory per decision, attributed to the agent that recorded it | A decision recorded from one tool reached two other agents' next briefs unprompted |
| Collective memory (learnings) | `precedent promote` (`memory_promote`) | The human gate from "an agent learned it" to team law | A Contributor account was refused promotion by Meko; after the owner promoted, the teammate's brief carried the decision |
| Conversations and decision traces | every `brief`, `review`, `learn` (`reasoning` + `plan` per turn) | The portal's decision-trace card shows what was retrieved and why | `precedent explain D12` links the decision to its source session and to each review that caught it |
| Token accounting | `track_token_usage` (`core.py: trace_run`) | Each agent run's real prompt and output tokens on the trace | A complete rules file costs 2.2x the prompt tokens of a brief (95% interval 1.9x to 2.6x) |
| Artifacts | `precedent review` (`artifact_put`) | Every review report and the design note, content-addressed | Each review row in the ledger carries the hash of its stored report; `explain` prints it |
| Self-learning | `precedent gaps`, `gaps --verify` | Which agent searches came back weak, and proof a fix worked | The webhook search went from 0.21 (weak) to 0.83 (strong) in Meko's own replay |
| Postgres in the datapack (AMP) | `ledger.py`, `precedent stats`, `explain` | Supersession, scope, checks, who broke what, full-text fallback | The stale rule reached the agent 0 of 15 times after the ledger join, 12 of 15 with Meko's hits alone |
| Sharing between accounts | `demo/two_accounts.py` | A second Meko account invited as Contributor | The teammate's change was blocked citing a decision another account's agent recorded |
| Projects and datapacks | `precedent init` | Datapack, AMP cluster and project in one command | Six datapacks, one Postgres cluster with a schema per experiment |

27 Meko MCP tools are called by the shipped code; the full list is in
[docs/MEKO_USAGE.md](docs/MEKO_USAGE.md), with seven findings about Meko's behaviour that
shaped the design.

## Against the judging criteria

| Criterion | Where to look |
|---|---|
| Use of Meko (30%) | The table above; [docs/MEKO_USAGE.md](docs/MEKO_USAGE.md); the Postgres ledger joined into retrieval ([docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)) |
| Impact and usefulness (25%) | With four drifting rules files, agents wrote to a reversed rule on 45 of 60 tickets and 0 of 15 with Precedent (pre-registered). Reversed rules reaching the agent: 15 of 15 with a rules file, 0 of 15 with Precedent, and 3 of 3 against 0 of 3 on what agents then wrote. The review step on real pull requests ([#1](https://github.com/kaushik-srinivasan/precedent/pull/1), [#2](https://github.com/kaushik-srinivasan/precedent/pull/2)); 14 of 145 decision checks failed without shared context and none with it; Django's 60 latest commits reviewed against rules quoted from its own style guide; 694 Backstage pull requests replayed against its own ADRs |
| Technical execution (20%) | 130 tests with no network; an offline mode; a GitHub Action; five pre-registered experiments, one of them a null reported as a null; generated [METRICS.md](docs/METRICS.md) with Fisher tests, intervals, a regrade after a grader error, and a section on what did not work |
| Innovation (15%) | A decision ledger beside vector memory, so reversed decisions stop reaching agents: supersession chains, a model judge that can only waive with a reason, checks stored with the decision, `explain`, and review findings that feed back into briefs |
| Presentation (10%) | A [guided demo](https://kaushik-srinivasan.github.io/precedent/) with nothing to install, the [video script](VIDEO_SCRIPT.md), a [dashboard](https://kaushik-srinivasan.github.io/precedent/dashboard.html), a [clickable trace page](https://kaushik-srinivasan.github.io/precedent/trace.html) for every blocked change, [slides](docs/presentation.pdf), [pre-registration](docs/PREREG.md) of the experiments still running |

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

Add `--judge gemini:gemini-3-flash-preview` (Google's free tier, `GEMINI_API_KEY`) for a
model's second opinion: it waives flagged lines the decision allows, with a written reason,
and checks decisions that no pattern flagged. A real break or an unclear answer still blocks.

[.github/workflows/precedent-review.yml](.github/workflows/precedent-review.yml) runs the same
review on every pull request and fails the job when a decision is broken. It is live on this
repository: [pull request #1](https://github.com/kaushik-srinivasan/precedent/pull/1) was
blocked for using `smtplib` against decision D16, then passed once the change went through
`ledgerline.mailer`. The runner cannot reach the datapack's Postgres (the endpoint only accepts
listed addresses), so CI loads `precedent-ledger.json`, written by
`precedent ledger export precedent-ledger.json`; retrieval, traces and the stored report still
go to Meko, with a Contributor's key.

## Start from what a repository already has

```bash
precedent bootstrap path/to/repo                       # dry run: lists what it would record
precedent bootstrap path/to/repo --reviews comments.json --apply
```

`bootstrap` reads ADR folders (an ADR marked "Superseded by" becomes a supersession link, so
the old one is never handed to an agent), CONTRIBUTING and style guides (each rule sentence
becomes a proposal that cites its file and line), and a JSON file of pull-request review
comments in the shape GitHub's API returns. No model is involved, so the result is a list for a
maintainer to prune, and guide and review rules are recorded as proposals, never as law.

Run on Django: 21 proposals from its coding-style guide, now in the `precedent-django-style`
datapack next to the five hand-written decisions. Of 100 recent Django review comments, 2
passed the rule filter and neither was a team rule. Review comments were a poor source there;
the style guide was a good one. Full output: [bench/results/bootstrap-django.txt](bench/results/bootstrap-django.txt).

## Reproduce the numbers

```bash
pip install -e ".[dev]"
python -m pytest                                              # 130 tests, no network
export OPENCODE_BIN=/path/to/opencode                         # free models, no key needed
python -m demo.story --model-a opencode/<model> --model-b opencode/<model>
python -m demo.teach D08:claude_code:ledgerline D11:opencode:ledgerline D15:opencode:ledgerline
python -m bench.run --model opencode/<model> --label main     # 30 runs per model
python -m bench.report --label main && python -m bench.dashboard --label main
```

Two further experiments are pre-registered in [docs/PREREG.md](docs/PREREG.md), pushed before
any run: whether agents write code that follows a *reversed* decision under an ADR-log rules
file, plain retrieval or Precedent (15 tickets, end to end), and how context size and brief
recall behave from 20 to 200 decisions. Results will be reported whatever they show.

## Repository map

```
precedent/        the package: meko client, ledger, checks, core, bootstrap, CLI, MCP server, prompt hook
integrations/     Claude Code, OpenCode, Codex, Cursor
demo/ledgerline/  the demo repository agents work on
demo/standards/   15 decisions (11 ADRs, 4 learned in sessions) and 20 org handbooks
demo/story.py     the live cross-agent run; demo/transcripts/story.json is what happened
demo/freshness_story.py   the reversed-decision story the guided demo and video replay
bench/            10 tickets, 3 context arms, grader, report, dashboard, raw results;
                  stale.py, scale.py, history.py (the pre-registered experiments), tracepage.py
tests/            130 tests against the in-process fake and SQLite
docs/             ARCHITECTURE, MEKO_USAGE, METRICS, PREREG, index.html (guided demo), dashboard.html, trace.html
```

## Does writing the reversal back into Meko fix it?

Partly. Measured on Meko's hits alone, with fifteen reversed decisions on a new datapack:

| | Old rule in the context | Old rule with no warning beside it |
|---|---|---|
| Before write-back | 14 of 15 | 14 of 15 |
| After write-back | 12 of 15 | 9 of 15 |
| After also deleting the old documents | 11 of 15 | 5 of 15 |

Write-back helps but does not close the gap. Meko refused 8 of the 15 memory edits, every one a
promoted memory, and the 5 cases still unwarned at the end are all promoted memories. The
ledger join is still what gets the count to zero. The "before" row skips the memory edit that
a reversal always attempted, so it is not the same condition as the 12 of 15 in the table at
the top.

## Honest limits

What did not work or did not differ, in one place. Nothing here is left out of
[docs/METRICS.md](docs/METRICS.md).

- **Against a complete, up-to-date rules file, agents comply just as well** (0 of 145 decision
  checks failed in both arms). Precedent's advantages over a rules file are the two in the
  table above: it stays current, and it costs less context.
- **A real project's history was mostly a null.** We replayed 694 merged pull requests from [Backstage](https://github.com/backstage/backstage)
against its own ADRs, in merge order, with ADR013 (`node-fetch`) superseded by ADR014 (native
`fetch`) at the moment it really was. The plan was public before any pull request was listed
([PREREG.md](docs/PREREG.md), Experiment 3). The result is mostly a null and is reported as
one: after the reversal nobody added `node-fetch`, so a stale rules file would have cost this
project nothing, and of 60 flagged lines only 1 was a real break (the rest are default exports
that Backstage's own loaders now require, which its ADR never recorded). What held: the replay
applied the reversal correctly, and no brief carried the superseded ADR. Details in
[METRICS.md](docs/METRICS.md#a-real-projects-own-history-backstage); every block is on the
[trace page](https://kaushik-srinivasan.github.io/precedent/trace.html).
- **The drift experiment has one agent family so far.** Its 45 of 60 comes from Claude Code
  sessions, one session per arm, so the tickets in an arm are not independent; the pass with
  free models and one run per ticket is still running. The Cursor and Copilot arms are an agent
  handed the file those tools read, not the tools themselves. By pattern alone the count was 37
  of 60; eight more were found by reading every unclear change, as registered.
- **Agents handed both the old and the new ADR have not written to the old one so far.** In
  the 17 runs of the pre-registered agent experiment completed to date (one model), no run in
  any arm produced code to the stale rule. The stale rule does its damage when the context
  holds only the old rule, as in the story above.
- The demo repository is small. A capable model already infers most conventions from the code
  it can read, which is why the no-context arm is not a disaster. The decisions that still get
  broken are the ones code cannot express.
- Free model tiers cap daily use, so the repeat of the ten benchmark tickets is partial; the
  arms are compared only on (model, ticket) cells where all three completed.
- Checks are regular expressions on added lines, with an optional model judge. The judge was
  measured once, with one free-tier model, on 76 lines; it still blocks 4 lines a reader would
  allow.
- Retrieval was tuned on the ten benchmark tickets (recall 0.86); on ten held-out tickets it is
  0.78, and at 200 decisions it falls to 0.69.
- Sharing between people was tested with one invited teammate account (Contributor); see
  docs/MEKO_USAGE.md. Roles beyond Owner and Contributor were not exercised.
- Project history in the demo (incidents, PR numbers, org handbooks) is synthetic. The org
  handbooks were drafted by a model.

## Licence

Apache-2.0. Built with AI coding tools, as the hackathon allows.
