# ADR-69: Failed payments are logged as errors

- Status: Accepted
- Decision ID: D69
- Supersedes: ADR-59

## Decision

Log a failed payment attempt with log.error('payment_failed', ...). Warnings are not paged, and a failed payment needs a person to look.

## Applies when

Code records that a payment attempt failed.
