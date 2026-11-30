# ADR-23: Background jobs are cron entries

- Status: Accepted
- Decision ID: D23
- Applies to: ledgerline/**/*.py

## Decision

Schedule recurring work by adding a line to ops/cron.txt that runs a script under scripts/.

## Applies when

Code needs to run on a schedule or in the background.
