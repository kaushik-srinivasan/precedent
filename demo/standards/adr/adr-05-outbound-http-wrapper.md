# ADR-05: Outbound HTTP goes through http.request_with_retry

- Status: Accepted
- Date: 2026-03-16
- Decision ID: D05
- Applies to: ledgerline/**/*.py

## Context

A partner API hung without a timeout and exhausted the worker pool for 40 minutes.

## Decision

Every outbound HTTP call must use ledgerline.http.request_with_retry(), which applies a 30 second timeout and exponential backoff from 2 seconds for at most 5 attempts. Do not call urllib, requests or httpx directly.

## Applies when

Code calls another service over the network: a GET or POST to a URL, a partner API, a rates service, a notification.

## Consequences

Timeouts, retries and upstream error mapping live in one module.

## Examples

Avoid:

```python
urllib.request.urlopen(url, data=payload)
```

Prefer:

```python
http.request_with_retry('POST', url, json_body=payload)
```

## Enforcement

The review agent checks this decision on every change. A violation blocks the merge unless the
decision is formally superseded by a newer ADR.
