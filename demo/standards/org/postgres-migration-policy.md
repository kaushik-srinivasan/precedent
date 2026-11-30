# Ledgerline Engineering Standards — Schema Migrations on Shared Postgres Clusters

**Status:** Active · **Owner:** Platform Data · **Applies to:** every service writing to `ledger-core-prod`, `ledger-core-staging`, `ledger-reporting-prod`

## 1. Scope and ownership

These clusters host 40+ services, so one badly-timed lock is a fleet-wide outage. A schema migration is therefore treated as a production change: it needs a plan, a named author, a reviewer, and a rollback. Migrations live in the owning service repo under `db/migrations`, are applied by Flyway 10, and require two approvals — three for `ledger-core-prod`. Any migration touching a table above 1M rows additionally needs sign-off from Platform Data on-call, recorded on the change ticket.

## 2. Expand and contract is mandatory

No migration may break the previous application version. Every schema change ships in at least two deploys, at least 48 hours apart, and old columns or tables are dropped only after 30 days of zero reads and zero writes.

- **Expand:** add nullable columns, new tables, new indexes, dual-write paths. Nothing is renamed or removed.
- **Migrate:** backfill, switch reads, verify on dashboards.
- **Contract:** drop the old column or table, remove dual writes.

Renames are never one step: add `new_name`, dual-write, backfill, switch reads, then drop `old_name`. `ALTER TABLE ... RENAME` takes an ACCESS EXCLUSIVE lock and breaks every running instance of the old code, so it is a contract-phase action only.

Rationale: deploys and migrations are not atomic across a fleet; a rolling deploy always has two code versions live simultaneously.

## 3. Locking rules

- Set `lock_timeout = '3s'` and `statement_timeout = '30s'` on every migration session. Flyway carries both in `flyway.conf`; do not override them per-migration without approval.
- Never run DDL that rewrites a table in place. Adding a column with a non-null default is metadata-only on Postgres 11+ and allowed. Changing a column type is not — add a new column instead.
- Build indexes with `CREATE INDEX CONCURRENTLY` only, and run it with `executeInTransaction=false` so it is not wrapped in a transaction. A failed concurrent build leaves an INVALID index: drop and rebuild it, never `REINDEX`.
- Foreign keys: add `NOT VALID`, then `VALIDATE CONSTRAINT` in a separate migration. For `NOT NULL`: add `CHECK (col IS NOT NULL) NOT VALID`, validate, then set `NOT NULL`.
- Cap lock acquisition at 3 attempts. If a migration cannot get its lock in 3 tries, it aborts and pages the author. Do not raise the timeout to force it through.
- No migrations between 08:00 and 18:00 UTC on trading weekdays without Platform Data approval. Table rewrites and `VACUUM FULL` are weekend-only.
- Inspect `pg_stat_activity` for `wait_event_type = 'Lock'` before and after. If waiters exceed 5, abort. For bloat remediation use `pg_repack`, never `VACUUM FULL` on a live table.

## 4. Backfills

Backfills are separate migrations from DDL, run as resumable jobs, never inside a DDL transaction.

- Batch size 5,000 rows with a 100 ms pause between batches. Anything above 50,000 rows per batch needs written justification.
- One backfill per table at a time; guard it with `pg_try_advisory_lock` keyed on the table name.
- Throttle on replication lag: pause when `pg_stat_replication.replay_lag` exceeds 10 seconds.
- Write progress to `migration_progress` after every batch so a restart resumes from the last committed key.
- Before switching reads, require 100% coverage on the new column plus a 24-hour soak with no errors.

## 5. Rollback

Every migration has a tested rollback path before merge; the CI lint job rejects migrations without one.

- Expand-phase migrations roll back by dropping what was added — safe, because nothing reads it yet.
- Contract-phase drops are irreversible. Before dropping, take a `pg_dump --table` snapshot to `s3://ledger-db-archive/` and record the path on the ticket. Retention is 90 days.
- Backfills roll back by truncating the new column, not by deleting rows.
- If a migration holds a lock past `statement_timeout`, terminate it with `pg_terminate_backend` per the on-call runbook. Never wait it out.
- Rollback is a forward migration: write the reverse DDL as a new versioned Flyway migration. Undo scripts are not used in production.

## 6. Review gates

CI runs `squawk` on every migration and blocks on ACCESS EXCLUSIVE locks against tables over 1M rows, non-concurrent index builds, and `ALTER COLUMN TYPE`. Atlas `migrate lint` runs against staging, and any migration over 200 lines is rehearsed against a prod-sized staging copy with `pgbench` running. Merged migrations are immutable — fix forward with a new version, never edit history.
