# ADR-06: Log structured events, never print

- Status: Accepted
- Date: 2026-03-23
- Decision ID: D06
- Applies to: ledgerline/**/*.py

## Context

On-call could not query free-text logs during the March incident.

## Decision

Log through ledgerline.log.get_logger(__name__) with an event name and keyword fields, for example log.info('refund_created', refund_id=...). Do not use print() or the stdlib logging module, and do not build messages with f-strings.

## Applies when

Code reports progress, records that something happened, or writes diagnostics.

## Consequences

Every log line is one JSON object with ts, level, logger and event.

## Examples

Avoid:

```python
print(f'exported {n} rows')
```

Prefer:

```python
log.info('export_progress', rows=n)
```

## Enforcement

The review agent checks this decision on every change. A violation blocks the merge unless the
decision is formally superseded by a newer ADR.
