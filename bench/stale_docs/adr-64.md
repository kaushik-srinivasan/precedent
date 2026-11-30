# ADR-64: Tokens come from the secrets module

- Status: Accepted
- Decision ID: D64
- Supersedes: ADR-49

## Decision

Generate one-time tokens with secrets.token_urlsafe(32). uuid4 is not a security token and is not used for them.

## Applies when

Code creates a password-reset, invite or other one-time token.
