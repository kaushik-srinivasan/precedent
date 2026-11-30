# ADR-66: Email is validated with parseaddr

- Status: Accepted
- Decision ID: D66
- Supersedes: ADR-53

## Decision

Validate email addresses with email.utils.parseaddr and require a dot in the domain. Regular expressions are not used for email validation.

## Applies when

Code checks that a string is an email address.
