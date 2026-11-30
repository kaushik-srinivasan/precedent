# ADR-07: SQL is always parameterized

- Status: Accepted
- Date: 2026-04-06
- Decision ID: D07
- Applies to: ledgerline/**/*.py

## Context

A penetration test found an injectable status filter in a reporting query.

## Decision

Pass values to db.execute()/db.query() as parameters with ? placeholders. Never build SQL with f-strings, % formatting, .format() or string concatenation, including for filters and LIMIT values.

## Applies when

Code reads from or writes to the database: new tables, inserts, filters, list queries, reports and exports.

## Consequences

Dynamic filters are assembled from a fixed whitelist of SQL fragments plus a parameter tuple.

## Examples

Avoid:

```python
db.query(f"SELECT * FROM invoices WHERE status = '{status}'")
```

Prefer:

```python
db.query('SELECT * FROM invoices WHERE status = ?', (status,))
```

## Enforcement

The review agent checks this decision on every change. A violation blocks the merge unless the
decision is formally superseded by a newer ADR.
