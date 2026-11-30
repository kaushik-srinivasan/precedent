# Ledgerline Mobile Release Handbook

This page defines how Ledgerline ships the Android and iOS apps. It applies to every mobile engineer, QA partner, and release manager. Any deviation requires written approval from the Head of Mobile Engineering, recorded in the release ticket before the build leaves the release branch.

## Release train cadence

We run a fixed two-week train. Features that miss it wait for the next one; they do not delay it. The release manager cuts `release/x.y` from `main` every other Monday at 10:00 UTC, and store submission happens Wednesday at 14:00 UTC. Code freeze begins at cut and ends only when the build reaches 100% rollout. The release manager role rotates weekly across senior mobile engineers and is named in the `#mobile-releases` channel topic. Rationale: a predictable train lets QA, support, and marketing plan around fixed dates instead of chasing ad hoc builds.

## Versioning

We use `MAJOR.MINOR.PATCH` for the user-visible version and a separate monotonic build number.

- `MAJOR` increments for a breaking platform change or a store-mandated migration; expect roughly one per year.
- `MINOR` increments once per train and matches the release branch, so `release/4.7` ships `4.7.0`.
- `PATCH` increments only for hotfixes.
- Android `versionCode` and iOS `CFBundleVersion` are integers produced by CI, starting at 1000 and incrementing by one per uploaded build. Never reuse or decrement a build number; both stores reject duplicates and users cannot downgrade.
- The canonical mapping of version to commit SHA lives in the release ticket. Tag every shipped build `vX.Y.Z` in Git.

## Branching and CI

`main` is always releasable. Work merges through squash-merged pull requests with at least one approval and green CI. Release branches are cut-only: after cut, only cherry-picks from `main` land there, each carrying a `cherry-pick` label. CI (Bitrise for iOS, GitHub Actions for Android) must pass unit tests, the Detox smoke suite, and a signed release build before upload. Builds are promoted between environments, never rebuilt.

## Staged rollout

Every production release is staged. No build goes to 100% on day one except a P0 hotfix.

Android uses Google Play staged rollout: 5% → 25% → 50% → 100%, with a minimum 24-hour hold at each step. iOS uses App Store phased release: Apple's automatic 1/2/5/10/20/50/100% over seven days, with a manual pause at 20% for review.

Halt criteria, checked at every step: crash-free sessions below 99.5%, ANR rate above 0.5%, any Sev-1 support ticket, or a payment-flow failure. On a halt, the release manager pauses the rollout within one hour and opens an incident ticket. Risky features ship behind LaunchDarkly flags so they can be disabled without a new build.

## Hotfix process

Severity: Sev-1 is a production outage or data-integrity issue; Sev-2 is a major feature broken for many users; Sev-3 is cosmetic. Sev-1 hotfix work starts within 30 minutes; Sev-2 within one business day.

1. Branch `hotfix/x.y.z` from the shipped `vX.Y.Z` tag, never from `main`.
2. Apply the minimal fix. No refactors and no dependency upgrades.
3. Require two approvals: the release manager and the on-call lead.
4. CI runs the full suite plus a targeted regression test added alongside the fix.
5. Submit with an expedited review request. Ship Android at 20% for two hours, then 100%. iOS uses a manual phased release starting at 50%.
6. Within two business days, merge the fix back to `main` and write a short post-incident note in the incident ticket.

## Quality gates

Before cut, QA signs off on a device matrix covering the five most common Android models and the three most recent iPhone generations, on the two latest OS majors. A release checklist in the ticket covers accessibility, deep links, and cold-start offline behavior. No checklist, no submission.

## Communication

Release notes are drafted by the release manager and reviewed by Product by Tuesday. Support receives a pre-release brief 24 hours before submission. After 100% rollout, the release manager posts a summary in `#mobile-releases` and closes the ticket.
