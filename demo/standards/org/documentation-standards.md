# Ledgerline Engineering Handbook: Documentation Standards

This page defines how Ledgerline engineers write, store, review, and retire documentation. It applies to every repository in the `ledgerline` GitHub organisation. The test is practical: a new engineer or an on-call responder should find the authoritative answer in under five minutes without asking anyone.

## Principles

Three rules override personal preference. First, documentation lives with the code it describes, because a document that cannot be reviewed in the same pull request as the change will drift. Second, every fact has exactly one canonical home and everything else links to it. Third, write for the on-call engineer at 02:00: short sentences, explicit commands, no jargon. Prefer the imperative voice ("Run the migration") over description ("The migration can be run"). Define an acronym the first time it appears on a page.

## Where documentation lives

Canonical documentation is Markdown in Git. Each service repository contains a `/docs` directory:

```
docs/
  README.md
  runbooks/
  adr/
  architecture/
  archive/
```

Use kebab-case filenames (`deployment-runbook.md`), never spaces, and keep nesting to three levels. Backstage TechDocs renders these files nightly; MkDocs Material builds the handbook site. Confluence is a read-only archive since the 2025 migration — do not create pages there. Notion is allowed only for meeting notes and is never linked as an authority. Drafts belong in a branch or a GitHub Discussion, not a shared drive.

## Architecture Decision Records

Every decision that changes a public interface, a datastore, a vendor, or a security boundary needs an ADR. Files live in `docs/adr/` and are named `NNNN-short-title.md`, with a zero-padded four-digit sequence that is never reused. Start from `docs/adr/template.md`, which requires: Title, Status, Deciders, Context, Decision, Consequences, Alternatives Considered, and References. Status is one of Proposed, Accepted, Superseded, Deprecated, or Rejected.

Open the ADR as a pull request and leave it open for five business days. It needs two approvals: one from the owning team and one from the platform group. Merging marks it Accepted. Accepted ADRs are immutable; to change a decision, write a new ADR that lists the old one as Superseded and link both ways. Keep `docs/adr/README.md` as an index table. The architecture group audits that index each quarter and flags decisions older than two years for re-confirmation.

## README template

Every repository root has a `README.md` of at most 120 lines, in this order: project name and one-sentence purpose; ownership table with team, Slack channel, and on-call link; three bullets on what the service does; quickstart; architecture link; local development; testing; deployment; documentation index; licence. The quickstart must work copy-paste on a clean machine in under ten minutes; if it does not, fix the quickstart before shipping the feature. Do not paste credentials, internal hostnames, or dashboard screenshots older than 90 days. Limit badges to four.

## Diagrams

Diagrams are code. Use Mermaid inside Markdown for sequence, flow, and state diagrams, capped at 15 nodes so they stay readable. Use Structurizr DSL at `docs/architecture/workspace.dsl` for C4 context and container views; CI renders it and fails the build on syntax errors. Exported PNG or SVG files are generated artefacts and must never be edited by hand. Every diagram carries a title, an owner, its last-verified date, and alt text for screen readers. Restrict fills to the five approved palette tokens. Whiteboard photos are welcome in a discussion, never as the canonical source.

## Linking and discoverability

Use relative links between pages in the same repository so they survive a move to another renderer. Every page must be reachable from an index page within two clicks, and orphan pages fail the nightly docs job. Link to a section anchor rather than repeating content; duplicated paragraphs are the most common source of contradictions. When you cite code, link to the file path and line range, not a screenshot.

## Quality gates

`markdownlint` and `cspell` run in pre-commit and CI. Vale enforces the Ledgerline style guide, based on the Microsoft Writing Style Guide, at error level for headings and terminology. `lychee` checks links nightly and opens an issue on failure. A pull request that changes behaviour must either update the affected docs or carry the `docs-not-needed` label with a one-line reason. CODEOWNERS routes documentation reviews to the same owners as the code.

## Ownership and freshness

Every document starts with front-matter naming an owner, a review interval, and a status. Owners review their pages every 180 days; overdue pages receive the `stale` label and lose points in the Backstage scorecard. Runbooks are reviewed quarterly with the on-call rotation and exercised during game days. When a document is wrong, fix it in the same sprint or delete it — an outdated page is worse than a missing one.

## Retiring documentation

Move retired pages to `docs/archive/`, add a banner naming the replacement, and delete them after twelve months. Never leave two competing pages live. The documentation guild reviews this standard every six months and proposes changes through an ADR.
