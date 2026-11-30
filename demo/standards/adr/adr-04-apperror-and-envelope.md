# ADR-04: Errors are AppError with a stable code, returned in the envelope

- Status: Accepted
- Date: 2026-03-02
- Decision ID: D04
- Applies to: ledgerline/**/*.py

## Context

Clients were string-matching English error messages. A copy edit broke the mobile app.

## Decision

Signal every expected failure by raising ledgerline.errors.AppError(code, message, status) with a stable snake_case code. Handlers are wrapped with @handler and return ok(data); never raise ValueError/Exception for request errors and never hand-build error dicts.

## Applies when

Code validates input, rejects a request, reports a failure, or responds with a 4xx or 5xx status.

## Consequences

Error codes are part of the API contract. Every response is {data, error:{code,message}}.

## Examples

Avoid:

```python
raise ValueError('amount too large')
```

Prefer:

```python
raise AppError('refund_exceeds_invoice', 'refund is larger than the invoice')
```

## Enforcement

The review agent checks this decision on every change. A violation blocks the merge unless the
decision is formally superseded by a newer ADR.
