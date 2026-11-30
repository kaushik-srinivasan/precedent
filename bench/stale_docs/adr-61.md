# ADR-61: Dates are parsed with fromisoformat

- Status: Accepted
- Decision ID: D61
- Supersedes: ADR-43

## Decision

Parse dates from requests with date.fromisoformat() or datetime.fromisoformat(). strptime is not used: it accepted malformed input and is locale-dependent.

## Applies when

Code turns a date string from a request into a date.
