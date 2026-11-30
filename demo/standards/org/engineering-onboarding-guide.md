# Ledgerline Engineering: New Engineer Onboarding Guide

Welcome to Ledgerline. This page covers your first five working days and is maintained by the Developer Experience (DevEx) team. Read it end to end on day one, then keep it bookmarked; it is reviewed every quarter and every rule below has an owner.

## Before Day One

Your manager raises the access request in Linear under the `ENG-OPS` team at least five business days before your start date. You should receive a 14-inch MacBook Pro (or a ThinkPad X1 running Ubuntu if you prefer Linux), an Okta invitation, a 1Password invitation to the `Engineering` vault, and a Slack invite to `#eng-announcements`. Anything missing by your first morning: post in `#help-it` and tag `@devex-oncall`. Target response is two business hours.

## Day 1: Accounts and Orientation

- Enrol a hardware security key in Okta. SMS second factors are disabled org-wide; if you do not have a key, IT issues one the same day.
- Join `#eng`, `#eng-announcements`, `#help-it`, `#incidents`, and your team channel. Mute everything else.
- Spend 30 minutes on the Engineering Handbook index in Notion, then read "How We Ship".
- Meet your onboarding buddy for 60 minutes. They clone `ledgerline/platform` with you and run `make bootstrap`.

## Day 2: Green Build

Goal: `make bootstrap && make test` passes locally before you leave. If it does not, that is a DevEx bug, not your failure: file it in Linear with the `devex-friction` label and paste the failing step in `#help-devex`. Then ship one documentation-only pull request. Branch names follow `initials/short-slug`; one approval is required; CI must be green before merge.

## Day 3: Shadow On-Call

Shadow the primary on-call for two hours. You do not hold the pager and you do not act; you watch, ask questions, and read the runbook they use. Afterwards, read the three most recent incident retrospectives in Notion. This is the fastest way to learn how the platform actually behaves under pressure.

## Day 4: First Real Change

Pick a `good-first-issue` from your team's Linear backlog. Changes under `services/payments` or `services/ledger-core` need two approvals; everything else needs one. Keep pull requests under 400 changed lines and split larger work. Request review in the team channel, not by direct message.

## Day 5: Retro and Plan

Hold a 45-minute retro with your manager and buddy. File every point of friction in Linear under `devex-friction`. Draft your 30/60/90 plan in Notion and share it in your team channel so others can calibrate expectations with you.

## Environments

Ledgerline has three tiers. Local runs on your machine via Docker Compose. Staging mirrors production topology at roughly one-tenth scale. Production is customer-facing and change-controlled.

| Tier | Purpose | Access | How changes land |
|---|---|---|---|
| Local | Day-to-day development | None required | Your machine |
| Staging | Integration and demos | Okta group `eng-staging` | Merge to `main` auto-deploys in about five minutes |
| Production | Customer traffic | Just-in-time, four-hour expiry | Manual "Promote" in Argo CD |

Staging data is synthetic and refreshed weekly by the Data Platform team. Never copy production data into staging; ask in `#help-data` instead. Production access needs your manager's approval through Okta, and `kubectl apply` against production is blocked by policy. All production changes go through Argo CD inside the change window posted in `#eng-announcements`.

## Who to Ask

Ask in channels, never in DMs; the next hire benefits from the answer.

| Topic | Team | Channel | Response target |
|---|---|---|---|
| Laptop, Okta, VPN | IT Service Desk | `#help-it` | 2 business hours |
| Repos, CI, tooling | DevEx | `#help-devex` | 1 business day |
| Cloud and Kubernetes | Platform | `#help-platform` | 1 business day |
| Warehouse and dashboards | Data Platform | `#help-data` | 1 business day |
| Security review | Security | `#help-security` | 2 business days |
| Leave, payroll, benefits | People | `#help-people` | 1 business day |

If a request misses its target, escalate in `#eng-leads` and tag the team's tech lead. For anything about your own work, ask your buddy first, then your manager.

## Team Rituals

- Standup is 15 minutes, async-first in the team's Slack canvas, with a live session on Tuesdays only.
- Sprints run two weeks; planning is the first Monday, and the retro is the last Thursday.
- Engineering demo is Thursday, 30 minutes, two ten-minute demos, no slides.
- Wednesday afternoons are meeting-free for focused work.
- Every Sev-1 and Sev-2 gets a blameless retrospective within five business days.
- One Learning Day per quarter: no meetings, build or study whatever you like.

## Week-One Exit Criteria

You are done when bootstrap and tests pass, one pull request is merged, on-call is shadowed, the 30/60/90 plan is shared, and security awareness training (45 minutes) is complete. Your manager confirms this in your first one-to-one, which is weekly and 30 minutes for your first 90 days.

## House Rules

Write it down in Notion; if it is not written, it did not happen. Review others' work within one business day. Prefer small, reversible changes. Ask early and ask in public.
