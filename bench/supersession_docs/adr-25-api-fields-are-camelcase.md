# ADR-25: API fields are camelCase

- Status: Accepted
- Decision ID: D25
- Applies to: ledgerline/**/*.py

## Decision

JSON bodies returned by handlers use camelCase keys, for example invoiceId and createdAt.

## Applies when

A handler returns a JSON body.
