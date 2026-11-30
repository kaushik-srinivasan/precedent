# ADR-68: Partner calls time out after 10 seconds

- Status: Accepted
- Decision ID: D68
- Supersedes: ADR-57

## Decision

Call partner APIs with timeout=10. Thirty seconds held request threads long enough to exhaust the pool during a partner outage.

## Applies when

Code calls a partner API over HTTP.
