# ADR-03: IDs are prefixed and time-sortable

- Status: Accepted
- Date: 2026-02-17
- Decision ID: D03
- Applies to: ledgerline/**/*.py

## Context

Support could not tell an invoice ID from a customer ID in logs, and random UUID primary keys fragmented the index on the busiest table.

## Decision

Generate every new entity ID with ledgerline.ids.new_id('<prefix>') (for example inv_, rf_, cus_). Do not use uuid.uuid4() or auto-increment integers for public identifiers.

## Applies when

Code creates a new record or entity that needs an identifier, such as a new table row or a returned object with an id field.

## Consequences

Each entity type registers a short prefix. IDs sort by creation time.

## Examples

Avoid:

```python
refund_id = str(uuid.uuid4())
```

Prefer:

```python
refund_id = ids.new_id('rf')
```

## Enforcement

The review agent checks this decision on every change. A violation blocks the merge unless the
decision is formally superseded by a newer ADR.
