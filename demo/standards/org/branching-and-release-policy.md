# Ledgerline Engineering Handbook: Branching, Commits, Releases, and Changelogs

This page defines how Ledgerline engineers branch, commit, tag, and document releases. It applies to every repository in the `ledgerline` GitHub organization unless a repository's `CODEOWNERS` file names a documented exception. The goals are a linear, auditable history; predictable release numbers; and a changelog customers and auditors can trust.

## Branching model

- `main` is the only long-lived branch. It is always releasable, protected by branch rules, and receives no direct pushes.
- Work happens on short-lived branches cut from `main`. Open a pull request within one business day and merge within five; anything longer ships behind a feature flag instead of a long-running branch.
- Name branches `<type>/<ticket>-<slug>`, for example `feat/LED-412-ach-batch-import`. Allowed types: `feat`, `fix`, `chore`, `refactor`, `docs`, `test`, `perf`, `ci`.
- There is no `develop` branch and no standing release branch. Linear history is preserved by rebasing onto `main` and squash-merging, so each pull request becomes exactly one commit on `main`.
- Release branches named `release/<major>.<minor>` exist only while an older major version is inside its twelve-month support window.
- Rationale: a single trunk keeps review, testing, and rollback identical for every change, and removes the drift that parallel long-lived branches create.

## Commit messages

Ledgerline uses Conventional Commits 1.0.0. Every subject follows `<type>(<scope>): <subject>`, is written in the imperative mood, lowercase, at most 72 characters, and ends without a period. Example: `fix(payments): reject duplicate settlement batch`.

- Body text is optional, wrapped at 100 characters, and explains why the change exists rather than restating the diff.
- Footers carry references and breaking changes: `Refs: LED-412` and `BREAKING CHANGE: <description>`.
- Scopes come from a fixed list: `ledger`, `payments`, `auth`, `reporting`, `infra`, `deps`. A new scope requires review from a staff engineer.
- `commitlint` with `@commitlint/config-conventional` runs from a Husky `commit-msg` hook and again in CI; a non-conforming subject fails the build.
- Squash-merge titles must also conform, because that title becomes the commit on `main`.

## Pull requests and review

- Keep pull requests under 400 changed lines, excluding generated files and lockfiles. Split larger changes.
- One approval is required; two are required for anything touching `ledger` or `payments`. Approvals are dismissed when new commits are pushed.
- Required CI checks: `lint`, `unit`, `integration`, `build`, and `commitlint`. Authors never merge their own pull requests.
- Branch protection on `main` requires a passing build, an up-to-date branch, and review; force pushes and deletions are blocked.
- Reviewers respond within one business day. Pull requests idle for ten business days are closed and rebased before reopening.

## Release tagging

- Versions follow Semantic Versioning 2.0.0 as `MAJOR.MINOR.PATCH`. Tags use the form `v2.4.0` and are created only on `main`.
- Tags are annotated and signed (`git tag -s v2.4.0 -m "..."`) with the release engineer's GPG or SSH key; lightweight tags are rejected.
- CI runs `git verify-tag` and confirms the tagged commit is an ancestor of `main` before publishing.
- Published tags are immutable. Never move or delete one; ship a new patch release instead.
- Pre-releases use `v2.5.0-rc.1`. The tag message is copied verbatim from the matching changelog section.
- Releases ship on a weekly cadence from the latest `main`; security patches ship immediately.
- Major releases require a migration guide and one minor release of deprecation notice.

## Changelog policy

`CHANGELOG.md` lives at the repository root and follows the Keep a Changelog structure. It is generated with `git-cliff` from Conventional Commits, then reviewed by the release owner.

- Sections, in order: Added, Changed, Deprecated, Removed, Fixed, Security. An Unreleased section stays at the top.
- Every user-visible change gets an entry; internal chores, dependency bumps, and CI tweaks are omitted.
- Entries read `- **scope:** description (#123)`, written for customers, not for authors.
- The changelog update ships in the same pull request that prepares the release; it is never edited after the tag is published.
- Release owners verify the generated notes against merged pull requests before tagging.
- `git-cliff` configuration lives in `cliff.toml` and is owned by the release engineering team.

## Hotfixes

Hotfixes follow the normal path: branch `fix/<ticket>-<slug>` from `main`, open a pull request, pass every required check, and publish a patch version. Review requirements do not relax for `ledger` or `payments`. Because `main` is the only long-lived branch, no merge-forward step is needed.

## Tooling and enforcement

Enforcement is automated wherever possible: Husky and `lint-staged` locally, `commitlint`, `git-cliff`, and GitHub Actions in CI, plus branch protection rules on `main`. `CODEOWNERS` assigns review ownership per directory. Exceptions require written approval from a staff engineer in the pull request and are recorded in the repository's `docs/exceptions.md`.
