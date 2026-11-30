# ADR-62: CSV goes through the csv module

- Status: Accepted
- Decision ID: D62
- Supersedes: ADR-45

## Decision

Write CSV with csv.writer. Joining fields by hand is not allowed: a customer name containing a comma broke a merchant's import.

## Applies when

Code produces CSV text.
