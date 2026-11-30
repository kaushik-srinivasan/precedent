# Ledgerline Third-Party Dependency Policy

## Purpose and scope

This policy governs every open-source and third-party package Ledgerline builds, ships, or runs. It applies to all repositories in the `ledgerline` GitHub organisation — services, shared libraries, mobile apps, and CI tooling — and covers transitive dependencies as well as direct ones. Platform Security owns the document and reviews it each January and after any supply-chain incident. Rationale: one unreviewed package can reach every service at once, so approval and licensing are treated as change control, not paperwork.

## Approval

- Every new dependency needs a Dependency Request issue from the repository template and two approvals: the owning team's tech lead and a Platform Security engineer. Target turnaround is 3 business days.
- Requests must state purpose, alternatives considered (including the standard library or building in-house), and maintenance health: a release in the last 12 months, at least two active maintainers, and an OpenSSF Scorecard of 5.0 or higher.
- A direct dependency that pulls in more than 20 new transitive packages requires the same review as the direct one.
- Packages must be published from a public source repository with signed releases (Sigstore/cosign or GitHub Artifact Attestations). Unsigned or unverifiable packages are rejected.
- Install scripts are banned by default. Any `preinstall`/`postinstall` hook must be listed in `.ledgerline/allow-scripts.json` and approved by Platform Security.
- The requester confirms the package name against the official registry listing to rule out typosquats, and internal scope names are reserved to prevent dependency confusion.
- All installs resolve through the internal Artifactory mirror; CI has no direct access to public registries.

## Licence allow-list

Allowed without further review: MIT, Apache-2.0, BSD-2-Clause, BSD-3-Clause, ISC, MPL-2.0, Unlicense, CC0-1.0, BlueOak-1.0.0, and PostgreSQL.

Conditional, requiring Legal sign-off recorded in FOSSA: LGPL-2.1/3.0 only when dynamically linked, EPL-2.0, and CDDL-1.0.

Denied outright: AGPL-3.0, SSPL, GPL-2.0/3.0, BUSL-1.1, Elastic-2.0, Commons Clause, and anything with no SPDX identifier or marked `UNLICENSED`.

FOSSA checks every pull request and ScanCode sweeps all repositories nightly; CI fails on a denied licence. Reviewers check the licence text itself, not just the metadata field. Each repository publishes a CycloneDX SBOM on every release and retains it for seven years. Unknown licences go to legal@ within 2 business days — we never merge on "we'll check later".

## Update cadence

Renovate raises grouped patch and minor PRs weekly on Monday mornings; security fixes bypass the schedule and open immediately. Major upgrades run quarterly, one per service at a time, with an owner named in CODEOWNERS. Runtime dependencies are pinned exactly and lockfiles are always committed; version ranges are allowed only for internal packages. Dependency PRs are reviewed within 5 business days, and PRs stale for 14 days are closed and regenerated next cycle. Patch and minor upgrades must keep the full test suite green before merge. The quarterly freshness report flags anything unreviewed for 18 months and blocks releases at 24 months. `knip` and `depcheck` run weekly to catch unused packages.

## Vulnerability SLAs

Scanning runs on every PR (Dependabot and Snyk), on container images at build and nightly (Trivy), and nightly across lockfiles (OSV-Scanner).

Remediation deadlines: Critical (CVSS 9.0+, or listed in CISA KEV) within 24 hours; High (7.0–8.9) within 7 calendar days; Medium (4.0–6.9) within 30 days; Low (3.9 and below) within 90 days. Remediation means an upgrade, a patch, or an approved compensating control — triage alone does not stop the clock. Anything exploited in the wild (CISA KEV, or EPSS 0.7+) jumps the queue to 24 hours and is raised in #sec-deps. Where no fix exists, remove or replace the package; otherwise the CTO signs a risk acceptance valid for 90 days and re-reviewed before expiry. The clock starts at detection, tickets are auto-created in Jira, a weekly breach report goes to Engineering Leadership, and each fix is verified by a rescan before the ticket closes.

## Exceptions and enforcement

Exceptions need the `dependency-exception` label, written justification, and Platform Security approval; they expire after 90 days with at most two renewals. CI blocks merges for non-compliance, and repeated violations escalate to the team lead. Platform Security audits a 10% sample of repositories each quarter and publishes findings on the engineering scorecard.

## Roles

Platform Security owns policy, tooling, and SLA reporting; team leads own their repositories' hygiene; Legal owns licence rulings. The CISO signs off this policy annually.
