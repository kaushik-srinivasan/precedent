# ADR-65: Temporary files come from tempfile

- Status: Accepted
- Decision ID: D65
- Supersedes: ADR-51

## Decision

Create temporary files with the tempfile module. Fixed paths under /tmp are not used: two workers overwrote each other's statements.

## Applies when

Code writes a generated file to disk for later pickup.
