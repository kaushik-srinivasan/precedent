# Ledgerline Engineering Handbook — Performance Budgets, Load Testing, and Capacity Planning

## 1. Principle

Performance is a product requirement, not an optimization pass. Every service and every page has a numeric budget, a named owner, and an automated check. A budget breach blocks merge or rollout the same way a failing unit test does. Budgets are set from user-perceived outcomes first and infrastructure limits second.

## 2. Web performance budgets

Measured on the p75 of real-user monitoring (RUM) over a rolling 7 days, segmented by device class. Field data wins over lab data whenever the two disagree.

| Metric | Budget (p75) |
|---|---|
| Largest Contentful Paint | 2.0s mobile, 1.2s desktop |
| Interaction to Next Paint | 150ms (target 100ms) |
| Cumulative Layout Shift | 0.05 |
| Time to First Byte | 500ms at edge, 300ms at origin |

Bundle and asset limits: 170KB gzipped JavaScript for the initial route, 50KB per lazy-loaded chunk, 60KB CSS, and no more than 40 requests on first load. Images ship in modern formats with explicit dimensions. Rationale: LCP and INP dominate perceived speed on mid-tier Android hardware, which is our median device; a 100KB bundle increase costs roughly 300ms of parse time there.

Enforcement runs in CI via Lighthouse CI against `budgets.json`. We take the median of five runs, assert on LCP, CLS, total blocking time, and transfer size, and treat any assertion as a hard failure. Web bundles also run through `size-limit` on every pull request.

## 3. API latency budgets

Server-side latency, measured at ingress and excluding client network time:

- Read endpoints: p50 ≤ 40ms, p95 ≤ 120ms, p99 ≤ 250ms.
- Write endpoints: p50 ≤ 80ms, p95 ≤ 250ms, p99 ≤ 500ms.
- Internal service-to-service calls: p99 ≤ 50ms.
- Availability: 99.95% monthly, giving a 21.6-minute error budget.

Rationale: averages hide the tail, and the tail is what users feel during peak. We alert on budget burn — 2% of the monthly allowance consumed in one hour pages the on-call engineer; 5% in six hours opens a ticket. Dashboards in Grafana track Apdex with T = 100ms alongside the percentile bands.

## 4. Load testing cadence

| Trigger | Scope | Tooling |
|---|---|---|
| Every merge to main | 50 virtual users, 2 minutes, smoke | k6 |
| Weekly | 30 minutes at 2× expected peak | k6 |
| Monthly | Full-scale at 3× peak, including AZ failover | k6 + Grafana |
| Quarterly | 4-hour soak at 1.5× peak | k6 |
| Every major release | Top 10 user journeys at 2× peak | k6 |
| Annually | Regional failover and disaster recovery | k6 + GameDay |

Every scenario is written in k6, lives under `/perf`, and is reviewed like production code. Thresholds are mandatory: a run with no pass/fail thresholds is not a test. Each run warms up for 5 minutes and discards the first 2 minutes of samples.

## 5. Load test standards

Monthly and quarterly runs execute against staging sized 1:1 with production; anything smaller yields directional results only and must be labelled as such. Test data is synthetic but shaped to production cardinality — same row counts, same distribution of hot keys — so caches and indexes behave realistically. Reports always include p50/p95/p99, throughput, saturation point, and the first resource to saturate. Results are committed to `/perf/results` with the commit SHA and run configuration so regressions are diffable.

## 6. Capacity planning

- Provision for 2× measured peak, with a floor of 40% headroom at peak.
- Maintain N+1 redundancy per availability zone; losing one zone at peak must not breach any SLO.
- Forecast from trailing 90-day p95 traffic, plus committed growth from the sales forecast, plus a 30% buffer.
- Scale-out triggers: CPU above 60% for 10 minutes, queue depth above 1,000, or p95 over budget for 15 minutes.
- Data stores stay below 70% CPU, 80% of connection limits, and 1 second of replication lag.

The platform team owns the capacity model, reviewed quarterly with each service owner. A service that cannot state its headroom number is treated as unplanned capacity.

## 7. Governance and exceptions

Any budget exception requires a named owner, a written justification, and an expiry no longer than 90 days, approved by the engineering lead and tracked on the PERF board. A release that regresses any budget by more than 10% is blocked from progressive rollout until fixed or excepted. Performance is reviewed monthly; capacity is reviewed quarterly. Ownership lives in the service catalog, and every service lists its performance owner next to its on-call rotation.
