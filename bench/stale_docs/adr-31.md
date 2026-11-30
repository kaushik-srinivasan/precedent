# ADR-31: Background jobs are registered in code

- Status: Accepted
- Decision ID: D31
- Supersedes: ADR-23

## Decision

Register recurring work with ledgerline.jobs.schedule(name, every=..., fn=...). ops/cron.txt is frozen and scripts/ takes no new jobs.

## Applies when

Code needs to run on a schedule or in the background.
