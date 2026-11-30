# ADR-67: Tax is rounded half to even

- Status: Accepted
- Decision ID: D67
- Supersedes: ADR-55

## Decision

Round computed tax with decimal.ROUND_HALF_EVEN (or Money.times_bps, which does the same). ROUND_HALF_UP is not used: it biased totals upward.

## Applies when

Code rounds a computed tax or fee.
