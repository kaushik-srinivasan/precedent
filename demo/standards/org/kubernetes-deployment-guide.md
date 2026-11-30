# Ledgerline Kubernetes Deployment Standards

This page defines the mandatory baseline for every workload Ledgerline runs on Kubernetes. It applies to all product teams, platform teams, and vendors shipping into Ledgerline clusters. Deviations require a written exception approved by the Platform Engineering lead and recorded in the service catalogue. These rules exist so that capacity planning, incident response, and audits behave predictably across dozens of teams.

## Scope and ownership

Every workload must declare an owning team in its manifests (`ledgerline.io/owner`) and a tier label (`tier: 1`, `2`, or `3`). Tier 1 covers payment authorization and settlement paths; Tier 2 covers customer-facing read paths; Tier 3 covers internal tooling. Tier determines the stricter rules below. Manifests live in the service repository and are reconciled by Argo CD; nobody applies to production with `kubectl apply` except during a declared incident, and that change must be back-ported to Git within one business day.

## Namespace model

Use one namespace per bounded context and environment, named `<domain>-<env>`, for example `payments-prod`, `ledger-stg`, `reporting-dev`. Do not share a namespace between teams. Platform namespaces (`kube-system`, `observability`, `ingress`) are off-limits to tenant workloads.

Every tenant namespace must ship with three guardrails in the same Argo CD application:

- A `ResourceQuota` capping aggregate consumption. Production defaults are 40 CPU cores and 160Gi memory; staging gets 25% of production; development gets 10%.
- A `LimitRange` supplying defaults when a container omits resources: request `250m` CPU / `256Mi` memory, limit `1` CPU / `1Gi` memory, and a per-container maximum of `4` CPU / `8Gi` memory.
- A default-deny `NetworkPolicy`, with explicit allow rules reviewed by the security team.

Kyverno rejects any namespace missing the labels `owner`, `cost-centre`, and `data-classification`. Cost allocation depends on these labels being correct.

## Resource requests and limits

Requests are a scheduling contract; limits are a safety valve. Both are mandatory.

- Set CPU requests to the p95 usage observed over the previous 14 days. Use Goldilocks in recommendation mode against staging to derive the first estimate, then confirm with production metrics from Prometheus.
- Memory limits must be `1.25x` to `1.5x` the memory request. A container that needs more than `8Gi` requires architecture review, because it usually indicates an unbounded cache.
- CPU limits are optional for Tier 3 but mandatory for Tier 1 and Tier 2, set to `2x` the request, to protect latency-sensitive neighbours from noisy bulk jobs.
- Tier 1 workloads run at Guaranteed QoS: requests must equal limits for both CPU and memory.
- Horizontal Pod Autoscalers target 70% of CPU request, with a minimum of 3 replicas in production and a maximum agreed with capacity planning.
- Never deploy a pod without requests. Kyverno blocks it in production; CI blocks it everywhere.

## Probes

Every container exposes three probes on a named port, never via `exec`.

- `startupProbe`: `periodSeconds: 10`, `failureThreshold: 30`. This gives JVM services up to five minutes to boot without tripping liveness.
- `livenessProbe`: hits `/healthz`, `periodSeconds: 10`, `timeoutSeconds: 2`, `failureThreshold: 3`. It must check only that the process is alive and able to serve; it must not call downstream dependencies, otherwise a partner outage restarts healthy pods.
- `readinessProbe`: hits `/readyz`, `periodSeconds: 5`, `timeoutSeconds: 2`, `failureThreshold: 2`. It may report dependency degradation so traffic drains away from the pod.

Set `initialDelaySeconds: 0` on liveness and readiness whenever a startup probe exists; the startup probe already covers boot time.

## Rollout strategy

Deployments use `RollingUpdate` with `maxUnavailable: 0` and `maxSurge: 25%` for Tier 1 and Tier 2. Tier 3 may use `maxUnavailable: 1`. Always set `minReadySeconds: 30`, `progressDeadlineSeconds: 600`, and `revisionHistoryLimit: 10`.

Every production Deployment ships with a `PodDisruptionBudget` of `minAvailable: 75%` (or `maxUnavailable: 1` for small fleets) so node drains cannot take a service below quorum. Spread replicas with `topologySpreadConstraints` across zones using `maxSkew: 1` and `whenUnsatisfiable: ScheduleAnyway`.

Tier 1 services roll out through Argo Rollouts canaries: 5%, 25%, 50%, then 100%, with a ten-minute analysis at each step. The analysis template reads Prometheus and aborts automatically if the success rate drops below 99.9% or latency exceeds the service SLO. Image tags must be immutable Git SHAs; `:latest` is rejected at admission.

## Enforcement and review

CI runs `kubeconform` for schema validation and `conftest` with the Ledgerline policy bundle on every pull request. Production admission is enforced by Kyverno in `Enforce` mode. Run `kubescape` weekly against all clusters and `kube-bench` monthly against node configuration. Production manifest changes need two approvals, one from the owning team and one from Platform; non-production needs one. Exceptions are recorded as a Kyverno `PolicyException` with a 30-day expiry and a linked ticket.
