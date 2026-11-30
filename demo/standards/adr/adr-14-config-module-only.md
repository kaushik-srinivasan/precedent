# ADR-14: Configuration is read only through ledgerline.config

- Status: Accepted
- Date: 2026-06-01
- Decision ID: D14
- Applies to: ledgerline/**/*.py

## Context

A typo in an environment variable name silently disabled webhook signing in staging.

## Decision

Read settings with ledgerline.config.get('NAME') and declare new settings in config._DEFAULTS. Do not read os.environ or os.getenv anywhere else.

## Applies when

Code needs a setting, secret, URL, API key or feature switch from the environment.

## Consequences

Unknown setting names raise immediately. Tests use config.override().

## Examples

Avoid:

```python
secret = os.environ.get('WEBHOOK_SECRET', '')
```

Prefer:

```python
secret = config.get('WEBHOOK_SECRET')
```

## Enforcement

The review agent checks this decision on every change. A violation blocks the merge unless the
decision is formally superseded by a newer ADR.
