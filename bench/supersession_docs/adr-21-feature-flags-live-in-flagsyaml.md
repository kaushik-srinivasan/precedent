# ADR-21: Feature flags live in flags.yaml

- Status: Accepted
- Decision ID: D21
- Applies to: ledgerline/**/*.py

## Decision

Read feature flags with ledgerline.flags.enabled('name'), which loads flags.yaml from the repository root at import time.

## Applies when

Code turns behaviour on or off with a feature flag.
