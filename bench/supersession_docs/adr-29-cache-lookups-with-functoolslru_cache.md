# ADR-29: Cache lookups with functools.lru_cache

- Status: Accepted
- Decision ID: D29
- Applies to: ledgerline/**/*.py

## Decision

Wrap slow lookups in functools.lru_cache(maxsize=1024) at module level.

## Applies when

Code keeps the result of a slow lookup to reuse it.
