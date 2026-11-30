# ADR-01: Money is integer minor units, never float

- Status: Accepted
- Date: 2026-02-03
- Decision ID: D01
- Applies to: ledgerline/**/*.py

## Context

In January a reconciliation run was off by 3 paise across 41,000 invoices because a late-fee job multiplied amounts by 0.015 and rounded. Binary floats cannot represent most decimal fractions, and the error only shows up in aggregate.

## Decision

Represent every monetary amount as integer minor units through ledgerline.money.Money. Never use float (or round()) for amounts, rates or fees; percentages are basis points applied with Money.times_bps(). Parse decimal strings from other systems with integer math or decimal.Decimal, never float().

## Applies when

Code computes, converts, formats, parses or stores a monetary amount, a fee, a percentage, an exchange rate or a total.

## Consequences

Rates are stored as basis points (1.5% = 150). Display formatting goes through Money.format(). Any division of money goes through Money.allocate() (see D11).

## Examples

Avoid:

```python
fee = round(invoice['amount_minor'] * 0.015)
```

Prefer:

```python
fee = Money(invoice['amount_minor']).times_bps(150)
```

## Enforcement

The review agent checks this decision on every change. A violation blocks the merge unless the
decision is formally superseded by a newer ADR.
