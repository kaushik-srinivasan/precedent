# ADR-27: Missing currency defaults to INR

- Status: Accepted
- Decision ID: D27
- Applies to: ledgerline/**/*.py

## Decision

When a request omits the currency, assume INR.

## Applies when

A handler accepts a monetary amount from a request.
