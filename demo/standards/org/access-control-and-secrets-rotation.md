# Ledgerline Engineering Handbook: Employee Access Control

**Owner:** Security Engineering · **Applies to:** all employees, contractors, interns, and vendor engineers with Ledgerline credentials · **Version:** 4.2

This page defines how workforce access is granted, used, reviewed, and removed. It is normative: deviations require a logged exception (Section 6). Service-to-service credentials are covered by the Machine Identity Standard, not here.

## 1. Single sign-on is the only front door

- Okta is the sole identity provider. No employee may hold a local password for Google Workspace, GitHub, AWS, Datadog, PagerDuty, Jira, or Slack. Local accounts discovered in an audit are disabled within one business day.
- All workforce accounts authenticate through Okta with Okta Verify FastPass. SMS and TOTP are fallback-only and require a 30-day exception. YubiKey 5 hardware keys are mandatory for production administrators, platform engineers, and finance approvers.
- Google Workspace, GitHub Enterprise, and AWS IAM Identity Center federate to Okta via SAML, with SCIM driving provisioning and deprovisioning. A user removed from an Okta group loses the downstream role automatically.
- People Ops creates the Okta profile on the start date; the hiring manager must approve the role bundle before first login. No approval, no account.
- Contractor accounts carry a hard expiry no later than the contract end date and never exceed 180 days without manager and Security re-approval.
- Shared logins are prohibited. Shared credentials live in 1Password vaults with named, individually audited access.
- Rationale: one identity, one revocation point, one audit trail.

## 2. Least privilege by default

- Every new hire starts read-only. There is no standing production write access for any engineer.
- AWS permission sets are scoped per team; `AdministratorAccess` is held by exactly six named platform administrators. Wildcard actions and resources are blocked at deploy time by Cloudsplaining and Parliament checks in CI.
- Elevation is just-in-time through Okta and IAM Identity Center, capped at four hours, and requires a linked ticket. Elevation beyond four hours needs a second approver.
- GitHub access is team-based. Organization owners are limited to three people; repositories require CODEOWNERS and protected branches.
- Production database access runs through Teleport, read-only by default. Writes require approval and are session-recorded.
- Datadog and PagerDuty roles are scoped to the on-call rotation; historical data access is separate from alert administration.
- New permissions require manager plus data-owner approval. Deny-by-default is the standard; allowlists beat blocklists.
- Rationale: limit blast radius when a single credential is compromised.

## 3. Break-glass access

- Each critical system (AWS organization root, Okta super-admin, Vault recovery, Google Workspace super-admin) has exactly two sealed break-glass accounts. Credentials are split 2-of-3 with Shamir shares: one in the physical safe, two in the Vault `breakglass` namespace.
- Break-glass is permitted only for Sev-1 or Sev-2 incidents, or a confirmed SSO outage. The user must open a PagerDuty incident and post in `#incidents` before use.
- Sessions expire automatically after 12 hours, are recorded, and require a second approver (on-call security lead) within 15 minutes.
- Every use triggers credential rotation immediately afterward, regardless of outcome, and a written review by Security within 24 hours.
- Test the seal quarterly and run an annual tabletop. Audit events go to an immutable Splunk index retained for 13 months.
- Rationale: keep an emergency path that is fast, rare, and impossible to use quietly.

## 4. Quarterly access reviews

- Reviews run in each quarter, opening the first Monday and closing after 14 days.
- In scope: every system with more than five users — Okta groups, AWS accounts, GitHub org, Google shared drives, production database roles, and Vault policies.
- Managers attest their reports; data owners attest data-plane roles; Security re-samples 10% of decisions.
- Revocations from a "no" are completed within five business days. Unresponsive managers are escalated on day 7 and auto-revoked on day 14.
- Targets: 100% completion, zero orphaned accounts, standing admin rights below 2% of headcount.
- Reports are generated in Okta Identity Governance and tracked in Jira project `ACCESS`.
- Offboarding: disable Okta within one hour of termination, revoke tokens and SSH keys within 24 hours, recover hardware the same week.
- Rationale: access that is never re-justified becomes permanent.

## 5. Secret rotation schedule

| Secret class | Maximum age |
|---|---|
| Okta API tokens | 90 days |
| AWS IAM access keys (where roles are impossible) | 90 days |
| GitHub fine-grained PATs | 90 days |
| CI/CD pipeline secrets | 90 days |
| TLS certificates | 90 days, ACME-issued |
| Third-party SaaS API keys | 180 days |
| Break-glass credentials | 180 days or immediately after use |
| Code-signing keys | Annual, witnessed ceremony |
| Vault dynamic database credentials | 1 hour |
| Vault service tokens | 24 hours |

Rotation is automated through Vault rotation jobs and AWS Secrets Manager rotation. Each secret has a named owner in Vault; unowned secrets are flagged monthly and deleted after 30 days. Secrets are never committed to repositories: gitleaks runs pre-commit and in CI, and GitHub push protection blocks known patterns. Manual rotations are tracked in Jira with a 30-day remediation deadline.

## 6. Enforcement and exceptions

Exceptions are filed in Jira project `SEC-EXC`, approved by the CISO, capped at 90 days, and expire automatically. Confirmed violations result in same-day access removal, manager notification, and repeat offenses escalating to HR. Security Engineering reviews this page annually; questions go to `#security`.
