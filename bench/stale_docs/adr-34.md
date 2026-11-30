# ADR-34: No in-process caches

- Status: Accepted
- Decision ID: D34
- Supersedes: ADR-29

## Decision

Do not cache in process memory (no lru_cache, no module-level dicts): workers served stale exchange rates for hours. Store reusable results in the cache_entries table with an expiry.

## Applies when

Code keeps the result of a slow lookup to reuse it.
