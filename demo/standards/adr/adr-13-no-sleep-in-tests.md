# ADR-13: Tests never sleep

- Status: Accepted
- Date: 2026-05-18
- Decision ID: D13
- Applies to: tests/**/*.py

## Context

The suite had grown to 9 minutes, 7 of them sleeping.

## Decision

Tests must not call time.sleep() or wait on the real clock. Control time with clock.freeze() and replace ledgerline.http.sleep when exercising retries.

## Applies when

A test involves waiting, delays, schedules, timeouts, retries or anything that happens later.

## Consequences

CI fails a test file that imports sleep.

## Examples

Avoid:

```python
time.sleep(3600)
```

Prefer:

```python
clock.freeze(start + timedelta(hours=1))
```

## Enforcement

The review agent checks this decision on every change. A violation blocks the merge unless the
decision is formally superseded by a newer ADR.
