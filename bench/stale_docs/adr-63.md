# ADR-63: JSON goes through ledgerline.wire

- Status: Accepted
- Decision ID: D63
- Supersedes: ADR-47

## Decision

Serialise API payloads with ledgerline.wire.dumps(obj). json.dumps with default=str is banned: it silently turned Decimal amounts into strings.

## Applies when

Code turns a payload into JSON text.
