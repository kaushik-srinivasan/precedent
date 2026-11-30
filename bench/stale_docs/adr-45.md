# ADR-45: CSV rows are joined by hand

- Status: Accepted
- Decision ID: D45

## Decision

Build CSV output by joining the fields of each row with ','.join(...).

## Applies when

Code produces CSV text.
