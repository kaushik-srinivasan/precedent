# ADR-02: Read time only through ledgerline.clock

- Status: Accepted
- Date: 2026-02-10
- Decision ID: D02
- Applies to: ledgerline/**/*.py

## Context

Three flaky tests and one production bug (an invoice marked overdue a day early in IST) traced back to naive datetimes and direct wall-clock reads.

## Decision

Business code must get the current time from ledgerline.clock.utcnow(). Never call datetime.now(), datetime.utcnow(), date.today() or time.time() directly; they make code untestable and have produced naive-datetime bugs.

## Applies when

Code needs the current time: due dates, overdue checks, expiry, scheduling, retries, elapsed time, or a default for 'now'.

## Consequences

Tests freeze time with clock.freeze(). All datetimes are timezone-aware UTC.

## Examples

Avoid:

```python
if datetime.now() > due: ...
```

Prefer:

```python
if clock.utcnow() > due: ...
```

## Enforcement

The review agent checks this decision on every change. A violation blocks the merge unless the
decision is formally superseded by a newer ADR.
