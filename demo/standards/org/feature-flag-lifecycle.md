# Feature Flag Lifecycle Standard

**Owner:** Platform Engineering **Scope:** every service, job, and client in the Ledgerline estate **Review cadence:** quarterly

Feature flags are production code. Every flag carries an owner, a purpose, an expiry, and a removal plan. This standard defines the rules; the `flag-lint` CI check enforces them automatically.

## 1. Naming

Flag keys follow `ll.<domain>.<feature>.<qualifier>`: lowercase, dot-delimited, ASCII only, maximum 48 characters.

- `<domain>` must be one of: `payments`, `ledger`, `onboarding`, `risk`, `reporting`, `infra`.
- Use hyphens inside a segment, never underscores or camelCase: `ll.risk.velocity-checks.enabled`.
- Never encode ticket numbers, dates, author names, or the words `temp`, `new`, `v2`, `test`. Those age badly and defeat search.
- Kill switches use the `ops.` domain and must name the failure mode: `ops.payments.settlement-writer.pause`.
- One flag controls one behaviour. A flag called `checkout-v2` that gates pricing, UI, and fraud rules is three flags wearing a trench coat.

Rationale: a predictable key lets `flag-lint`, Datadog monitors, and the ownership map resolve a flag to a team without human lookup.

## 2. Classification and maximum lifetime

Every flag declares a class in `flags.yaml`; the class sets a hard deadline.

| Class | Purpose | Maximum lifetime |
|---|---|---|
| Release | Hide unfinished work | 90 days |
| Experiment | A/B or holdout test | 60 days |
| Migration | Move traffic or data path | 120 days |
| Ops | Kill switch, circuit breaker | Permanent, annual review |
| Entitlement | Paid plan or contract gating | Permanent, product-owned |

Permanent classes are the only flags exempt from expiry, and they still require an owner and a documented rollback procedure.

## 3. Ownership

Each flag has exactly one owning team and one named steward, recorded in `flags.yaml` in the `ledgerline/flags` repository.

- Provision flags through the `ledgerline-flag` Terraform module; never create flags by hand in the LaunchDarkly UI.
- A provisioning PR needs approval from the owning team's CODEOWNERS plus one Platform reviewer.
- The steward acknowledges the flag in `#flag-owners` within two business days; silence blocks the PR.
- Team changes require ownership transfer within five business days.
- Unowned or orphaned flags are picked up by the nightly `flag-reaper` job, which files a Jira ticket in the `LEDGER` project and escalates to the engineering manager after ten business days.

## 4. Rollout stages

Ramps are gradual and reversible. The steward drives each stage through a LaunchDarkly change request; guarded rollouts watch Datadog monitors and roll back automatically when the error rate exceeds the seven-day baseline by two percentage points.

1. **Dark launch** — flag shipped off in production, exercised in staging for at least three business days.
2. **Dogfood** — enabled for the `ledgerline-staff` segment only, minimum 48 hours.
3. **Canary** — 1% of traffic, then 5%, holding 24 hours at each step.
4. **Ramp** — 25%, then 50%, holding 24 hours each.
5. **Full** — 100% for fourteen consecutive days before cleanup begins.

Rules: no ramp starts on Friday afternoon or the day before a public holiday; any engineer may flip a kill switch during an incident without approval, and the on-call must be able to disable a flag in under 60 seconds. Every stage transition is posted to the service's Slack channel with the monitor link.

## 5. Cleanup deadlines

A flag at 100% is technical debt with a countdown.

- Open the removal PR within ten business days of reaching full rollout; merge within twenty.
- Delete the flag resource, the dead branch, and its tests. Setting a flag permanently to `false` is not cleanup.
- `flag-reaper` runs nightly, comments on stale PRs, and after the grace period opens a removal PR itself. Stewards have five business days to merge it or record a justified extension.
- Extensions are capped at one per flag, thirty days, approved by an engineering manager, and written into `flags.yaml` with an expiry date.
- Experiment flags must link their results doc before removal; the finding outlives the flag.

## 6. Enforcement and review

`flag-lint` runs in GitHub Actions on every pull request and fails the build for invalid names, missing stewards, expired flags, or flags absent from Terraform. The monthly flag review, held on the first Tuesday, reports open flags per team, overdue cleanups, and permanent-flag drift to the VP of Engineering. Emergency kill switches created during a Sev1 or Sev2 may skip pre-registration but must be registered within 24 hours; naming rules are never waived.
