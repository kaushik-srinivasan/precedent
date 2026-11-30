# ADR-49: Tokens are uuid4 hex strings

- Status: Accepted
- Decision ID: D49

## Decision

Generate one-time tokens with uuid.uuid4().hex.

## Applies when

Code creates a password-reset, invite or other one-time token.
