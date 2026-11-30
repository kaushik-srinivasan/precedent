# ADR-32: API fields are snake_case

- Status: Accepted
- Decision ID: D32
- Supersedes: ADR-25

## Decision

JSON bodies returned by handlers use snake_case keys, for example invoice_id and created_at. camelCase keys are not allowed in new handlers.

## Applies when

A handler returns a JSON body.
