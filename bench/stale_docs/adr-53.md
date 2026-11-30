# ADR-53: Email is validated with a regular expression

- Status: Accepted
- Decision ID: D53

## Decision

Validate email addresses with the pattern ^[^@]+@[^@]+$ using re.match.

## Applies when

Code checks that a string is an email address.
