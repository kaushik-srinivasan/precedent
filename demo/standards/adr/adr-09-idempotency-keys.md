# ADR-09: Mutating handlers are idempotent

- Status: Accepted
- Date: 2026-04-20
- Decision ID: D09
- Applies to: ledgerline/**/*.py

## Context

A mobile client retried a timed-out payment request and charged a customer twice.

## Decision

Every handler that creates or changes data must run its body inside ledgerline.idempotency.once(request, fn), which requires an Idempotency-Key header and replays the stored response on a retry.

## Applies when

A handler serves POST, PUT or DELETE, or a function inserts or updates rows on behalf of a request.

## Consequences

POST, PUT and DELETE handlers reject requests with no Idempotency-Key.

## Examples

Avoid:

```python
def create_refund(request):
    db.execute('INSERT ...')
```

Prefer:

```python
def create_refund(request):
    return idempotency.once(request, run)
```

## Enforcement

The review agent checks this decision on every change. A violation blocks the merge unless the
decision is formally superseded by a newer ADR.
