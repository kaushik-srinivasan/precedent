# ADR-33: Currency is required

- Status: Accepted
- Decision ID: D33
- Supersedes: ADR-27

## Decision

A request that omits the currency is rejected with AppError('currency_required'). Never assume a default currency.

## Applies when

A handler accepts a monetary amount from a request.
