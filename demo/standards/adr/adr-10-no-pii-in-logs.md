# ADR-10: Personal data is redacted in logs

- Status: Accepted
- Date: 2026-05-04
- Decision ID: D10
- Applies to: ledgerline/**/*.py

## Context

A DPDP Act audit found customer email addresses in six months of application logs.

## Decision

Never log personal data in clear text. Email, phone, name, address, PAN and card numbers must be wrapped in ledgerline.log.redact() before being passed to a logger, or left out.

## Applies when

A log line could include a customer's email, name, phone or address, for example in signup or support flows.

## Consequences

log.PII_KEYS lists the field names reviewers look for.

## Examples

Avoid:

```python
log.info('customer_signed_up', email=email)
```

Prefer:

```python
log.info('customer_signed_up', customer_id=cid, email=redact(email))
```

## Enforcement

The review agent checks this decision on every change. A violation blocks the merge unless the
decision is formally superseded by a newer ADR.
