# ADR-59: Failed payments are logged as warnings

- Status: Accepted
- Decision ID: D59

## Decision

Log a failed payment attempt with log.warning('payment_failed', ...).

## Applies when

Code records that a payment attempt failed.
