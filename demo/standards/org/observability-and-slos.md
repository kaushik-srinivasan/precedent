# Ledgerline Observability Standards

Owner: Platform Reliability. Applies to every production service, background job, and gateway. Exceptions need an approved waiver in the `reliability-standards` repo and expire after 90 days.

## 1. Metrics naming

- Prefix every metric with `ledgerline_`, then subsystem, then signal: `ledgerline_payments_http_requests_total`.
- Use snake_case ASCII and a unit suffix. Counters end `_total`; durations end `_seconds`; sizes end `_bytes`; ratios end `_ratio` and stay in 0–1. Never encode units in labels.
- Follow Prometheus naming rules and OpenTelemetry semantic conventions where they overlap. Do not invent synonyms for `http_server_request_duration_seconds`.
- Labels carry bounded dimensions only. Hard caps: 12 labels per metric, 20 distinct values per label, 2,000 active series per service. Never place unbounded business values in labels; use exemplars instead.
- Use histograms, not summaries. Default latency buckets: 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10 seconds.
- Counters must be monotonically increasing and reset-safe; compute rates with `rate()` over at least four scrapes.
- The owning team reviews metric names in the service pull request. Renaming a shipped metric requires a 30-day dual-publish window.

Rationale: predictable names make alerts portable and prevent the cardinality explosions that take Prometheus down.

## 2. Dashboards

- One service dashboard per service, stored as JSON under `observability/dashboards/` and deployed through Grafana provisioning. No click-ops.
- Open with the four golden signals: traffic, errors, latency, saturation. Cap at eight panels; split by audience if you need more.
- Use RED for request-driven services and USE for infrastructure. Show p50, p95, and p99 latency; never show averages alone.
- Every panel uses the shared `$service`, `$region`, and `$window` template variables. No hard-coded service names.
- Each panel links to its runbook in the header. A dashboard without runbook links fails review.
- Default range is six hours with a 30-second refresh. Production dashboards must load in under three seconds.
- Review quarterly and delete panels nobody opened in 90 days, using Grafana usage analytics.

## 3. Tracing and sampling

- Instrument with the OpenTelemetry SDK and propagate context with W3C `traceparent`. No proprietary agents.
- Head-based sampling at 10% for all services. The collector applies tail-based sampling: keep 100% of traces with errors, 100% above 500 ms duration, and 100% of checkout and settlement paths; sample the remainder at 1%.
- Span names are low-cardinality: `HTTP GET /v1/payments/{id}`, never the resolved path. Cap attributes at 128 per span and 1 KB per attribute.
- Hold tracing overhead to 5%. If instrumentation adds more than 5% to p99 latency, cut attribute capture before cutting sample rate.
- Retain traces 14 days in Grafana Tempo and 30 days for error traces exported to long-term storage.
- Baggage is limited to eight keys and 512 bytes, and must never carry business data.

## 4. SLO definitions

- Every customer-facing service declares at least one availability SLO and one latency SLO in its `slo.yaml` manifest.
- Availability is successful requests divided by valid requests over a 30-day rolling window. Targets: 99.9% for tier-1 services, 99.5% for tier-2.
- Latency SLOs are threshold proportions: p99 under 300 ms for synchronous APIs and under 800 ms for settlement calls.
- Measure at the edge, at the load balancer or gateway, not inside the service, so client-visible behavior is what counts.
- Exclude planned maintenance only when announced five business days ahead and kept under 60 minutes.
- SLOs are versioned. Changing a target needs Platform Reliability approval and 14 days' notice to consumers.

## 5. Error budgets

- Error budget equals 1 minus the SLO. A 99.9% target allows 43.2 minutes of unavailability per 30 days.
- Burn-rate alerts fire at 14.4x over one hour (2% of budget) and 6x over six hours (5% of budget). Both conditions must hold before notifying the on-call engineer.
- At 50% budget consumed, the team schedules reliability work in the next sprint. At 100%, feature releases freeze until the budget recovers above 25%; only fixes and rollbacks ship.
- Every budget-exhausting incident gets a blameless review within five business days, with action items tracked to closure.
- Publish budget status weekly to the engineering channel and review it in the monthly reliability forum.
