# Ledgerline Engineering Handbook: CI/CD Pipeline Standards

This page defines the mandatory pipeline rules for every repository that ships to a Ledgerline shared environment. Release Engineering owns the standard; service teams own compliance. Rules marked **MUST** are enforced by branch protection or admission control, not by convention.

## Required Checks

Every pull request targeting `main` MUST pass the following checks before merge, all configured as required status checks in GitHub with "Include administrators" enabled:

- **Build** — reproducible compile/package step with a 15-minute budget; a pipeline exceeding 20 minutes fails the check and pages the owning team.
- **Unit and contract tests** — minimum 80% coverage on changed lines; contract tests run against the published consumer contracts.
- **Static analysis** — CodeQL plus the team's linter, with zero new high-severity findings.
- **Dependency and container scanning** — Snyk and Trivy; no critical or high vulnerabilities with a fix available. Exceptions require a 30-day waiver approved by Security.
- **Secret scanning** — GitHub push protection and a full-history scan; any hit blocks merge until the credential is rotated.
- **Infrastructure checks** — `terraform validate`, `tflint`, and a Conftest/OPA policy run for any change under `infra/`.
- **Signed commits and linear history** — enforced; squash-merge only.

Merges go through the merge queue, and a pull request that is not green against the current `main` is dequeued automatically. Direct pushes to `main` are disabled for everyone, including staff engineers.

## Build Caching

- Use the remote cache: GitHub Actions cache for CI jobs and BuildKit registry cache for container builds. Target a cache hit rate of 70% or better; Release Engineering tracks this weekly on the pipeline dashboard.
- Cache keys MUST include the lockfile hash, toolchain version, and build target. A key that omits any of the three is rejected in review.
- `main` has write access to caches; pull-request branches are read-only and get branch-scoped keys, so an untrusted branch cannot poison a shared cache.
- Never cache secrets, signing material, or test results. Cached outcomes that let a job skip execution are prohibited — a cache hit may speed compilation, never substitute for a test run.
- Caches expire after 7 days and are purged immediately on any suspected compromise.

## Artifact Promotion

- Build once, promote everywhere. Each commit produces exactly one image digest and one release tarball; the same digest moves from `dev` to `staging` to `production`. Rebuilding per environment is prohibited.
- Artifacts are immutable: tags are write-once, production artifacts are retained 90 days, and every deployment manifest addresses the digest rather than the tag.
- Every artifact is signed with Cosign and carries an SBOM and SLSA provenance attestation. Kyverno admission policy rejects unsigned images at the cluster boundary.
- Promotion is a pull request against the environment repository, reconciled by Argo CD. Staging requires one service-owner approval; production requires two, plus a linked change record.
- Minimum staging soak is 60 minutes with the smoke suite green before a production promotion pull request can be opened.
- Rollback is promotion of the previous digest, exercised monthly in a game day; the target is under 5 minutes from decision to healthy.

## Deploy Freezes

- Month-end close: no production deploys during the last two business days of the month and the first business day of the following month.
- Quarter-end and regulatory reporting windows extend the freeze to five business days; Release Engineering publishes the calendar 90 days ahead.
- A Sev-1 or Sev-2 incident automatically freezes deploys to the affected service until the incident commander lifts it.
- Security patches for critical vulnerabilities are exempt with Security approval and a single service-owner sign-off.
- Every freeze exception needs VP Engineering approval and is reviewed at the weekly change review.

## Exceptions

Break-glass bypasses are permitted only during active incidents. The engineer MUST open a follow-up ticket within one business day, and the bypass is reviewed within five business days. Repeated bypasses trigger a pipeline audit by Release Engineering.

## Ownership

Each service records its pipeline owner in `CODEOWNERS`. Release Engineering reviews this standard quarterly; changes ship as a pull request to this handbook and take effect on merge.
