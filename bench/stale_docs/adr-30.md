# ADR-30: Feature flags are settings

- Status: Accepted
- Decision ID: D30
- Supersedes: ADR-21

## Decision

Feature flags are ordinary settings named FLAG_<NAME>, read with ledgerline.config.get(). flags.yaml and ledgerline.flags are removed; do not use them.

## Applies when

Code turns behaviour on or off with a feature flag.
