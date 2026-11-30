# Ledgerline Analytics Engineering Standards: dbt Warehouse Conventions

This page is the normative reference for every model in the Ledgerline warehouse. It applies to all analysts and analytics engineers, is reviewed quarterly by the Data Platform guild, and any deviation requires a written exception in the model's YAML `meta` block. Tooling baseline: dbt Core 1.8 with the Snowflake adapter, SQLFluff 3.x, and `dbt-project-evaluator`.

## 1. Model layers

The warehouse has exactly four layers, and dependencies flow in one direction only: sources → staging → intermediate → marts. A model may reference models in its own layer or the layer immediately above it, never below.

- **Sources.** Every upstream table is declared in `models/staging/<source>/_<source>__sources.yml`. No model outside staging may reference a raw schema; `dbt-project-evaluator` fails the build on violations.
- **Staging (`stg_`).** One model per source table, strictly 1:1. Rename, cast, and deduplicate only — no joins, no aggregation, no business logic. Materialized as `view`. Keep each under 40 lines.
- **Intermediate (`int_`).** Reusable joins and derived logic that feeds more than one mart. Materialized as `view` by default; switch to `table` when three or more downstream models select from it or when it scans more than 10 million rows.
- **Marts (`dim_`, `fct_`, `rpt_`).** The only layer business users query. Dimensions are `table`; facts are `incremental` above 50 million rows and `table` below that. Every mart is documented, contracted, and tested.
- **Snapshots and seeds.** Snapshots live in `snapshots/` and use the `check` strategy; review them each quarter for stale tracked columns. Seeds are permitted only for static reference data under 1,000 rows and must be CSV files under version control.

## 2. Naming

All identifiers are lowercase `snake_case`, contain no spaces, and stay under 63 characters to respect warehouse identifier limits. Model names follow `<layer>_<domain>_<entity>`, for example `stg_payments_charge` or `fct_billing_invoice_line`.

- Dimensions are singular (`dim_customer`); facts are singular and named for their grain (`fct_invoice_line`); reporting models carry the `rpt_` prefix and a domain (`rpt_finance_monthly_summary`).
- Foreign keys end in `_id`; booleans start with `is_` or `has_`; counts end in `_count`.
- Banned abbreviations: `cust`, `acct`, `txn`, `amt`. Write `customer`, `account`, `transaction`. The canonical list lives in `docs/glossary.md`, and additions require guild approval.
- Every model, column, and source carries a non-empty `description`. `dbt docs generate` must complete with zero undocumented nodes.

## 3. Tests

Tests are mandatory, not advisory. The minimum for any model is `unique` and `not_null` on its primary key. Every foreign key gets a `relationships` test against its parent dimension. Every low-cardinality column with fewer than 20 distinct values gets `accepted_values`.

- Generic tests live in `tests/generic/`; singular tests live in `tests/` and are prefixed `assert_`.
- Severity is `error` for primary-key, foreign-key, and contract tests, and `warn` for freshness and volume. Error-severity failures block merges.
- Volume guardrail: apply `dbt_expectations.expect_table_row_count_to_be_between` to every fact, bounded at ±30% of the trailing seven-day average.
- Contracts are enforced (`contract: enforced: true`) on all mart models. Column removals or type changes require a two-release deprecation window.
- Coverage targets: 100% of marts and 90% of intermediate models must carry at least one non-key test. `dbt build` runs in CI on every pull request.

## 4. Freshness

Source freshness is configured per source and checked hourly by the Airflow `warehouse_freshness` DAG. Thresholds are set by data tier:

| Tier | Warn | Error |
|------|------|-------|
| 1 (revenue, risk) | 1 hour | 2 hours |
| 2 (product, support) | 6 hours | 12 hours |
| 3 (reference, marketing) | 24 hours | 48 hours |

Warn-level breaches post to `#data-quality`; error-level breaches page the on-call analytics engineer. A source without a tier assignment is treated as tier 1 until the owning team classifies it.

## 5. Review and ownership

Each domain folder has a `CODEOWNERS` entry, and mart changes need two approvals — one from the domain owner, one from the Data Platform guild. CI runs SQLFluff linting, `dbt parse`, and `dbt build --select state:modified+`. Pull requests touching marts update `CHANGELOG.md` with a one-line summary.
