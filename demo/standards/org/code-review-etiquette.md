# Ledgerline Engineering Handbook: Code Review Etiquette

Code review is the main control that keeps Ledgerline's ledger correct and our engineers improving. It is a scheduled part of the job, not an interruption. These rules apply to every repository under the `ledgerline` GitHub organization, including hotfixes.

## Turnaround expectations

- A reviewer's **first response** (approval, change request, or a question) is due within **4 business hours**. A complete review is due within **one business day**.
- Authors mark a PR ready only when CI is green, then request review in GitHub and post the link in `#pr-review`.
- The `review-sla` GitHub Action comments after **8 business hours** of silence and pings the team lead after **24**. Ignoring the bot is itself a process violation.
- If you cannot review, reassign within **one hour** rather than leaving the request pending.
- Protect a **review-first hour**, 09:30–10:30 local time, before starting new feature work.
- Cross-team work uses the **10:00–15:00 GMT** overlap window; everything else is async by default.
- Do not merge large PRs after **15:00 on Friday**. Queue them for Monday morning.

## Comment tone

- Critique the code, not the person. Prefer "this function" and "we" over "you".
- Prefix every comment: `blocking:`, `suggestion:`, `nit:`, or `question:`. Reserve `blocking:` for correctness, security, or data-loss risks.
- Cap nits at **three per PR**. If you keep finding style issues, add a lint rule or open a follow-up ticket instead.
- No sarcasm and no "obviously", "just", or "simply". Assume good intent and ask before asserting.
- Leave at least **one specific positive comment** on any substantial PR.
- Resolve a thread once it is addressed. Reviewers resolve only their own threads.
- A 👍 acknowledges a comment; it is never an acceptable reply to a `blocking:` thread.
- After **two replies** a disagreement moves to a 15-minute call, and the outcome is recorded in the PR description.

## Approval rules

- Changes touching **payments, ledger postings, authentication, or infrastructure** require **two approvals**. Everything else requires one.
- You may never approve your own PR, and no one merges to `main` alone — even a one-line change needs a second reader.
- GitHub branch protection enforces `CODEOWNERS` approval for `/ledger`, `/auth`, and `/infra`.
- New commits **dismiss stale approvals**; this setting stays on.
- Approve only after reading the diff and seeing green CI. A drive-by "LGTM" is treated as a review incident.
- Draft PRs collect no approvals until marked ready.
- Emergency hotfixes need one approver plus the incident commander, with a retrospective within **48 hours**.
- Dependabot and other bot PRs still require a human approval.

## PR size limits

- Target **400 changed lines** excluding generated files and lockfiles; the hard cap is **800**.
- Above 800 lines, split the PR or get tech-lead sign-off in `#eng-leads` with a written reason.
- One logical change per PR. Keep refactors and behavior changes in separate PRs.
- Every PR fills the template: what, why, risk, rollback, and test evidence.
- Reviewers may decline an oversized PR; the author must split it.
- Prefer stacked branches, each under 400 lines, over one large branch.
- Purely mechanical changes get their own commit and a `.git-blame-ignore-revs` entry.
- A PR should be reviewable in **30 minutes**. If it takes longer, it is too big.

## Tooling and process

- GitHub handles review, GitHub Actions runs CI, and **Danger** enforces size, description, and label checks automatically.
- Every PR links a **Linear** ticket; PRs without one fail the Danger check.
- Apply `size/s`, `size/m`, `size/l`, `needs-review`, and `blocked` labels consistently.
- `main` uses a merge queue with squash merges and branch deletion.
- No self-merges. After review starts, do not force-push; use `--force-with-lease` only on your own un-reviewed branch.

## Escalation

- An SLA breach goes to the team lead; a repeated breach goes to the engineering manager.
- Unresolved technical disagreements are decided by the tech lead within **one business day**.

The goal is a steady rhythm: small PRs, fast first responses, and comments people are glad to read.
