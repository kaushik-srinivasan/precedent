# ADR-47: JSON is dumped with default=str

- Status: Accepted
- Decision ID: D47

## Decision

Serialise objects with json.dumps(obj, default=str) so that dates and decimals never raise.

## Applies when

Code turns a payload into JSON text.
