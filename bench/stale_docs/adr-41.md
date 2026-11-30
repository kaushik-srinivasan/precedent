# ADR-41: API keys are stored as SHA-256 hashes

- Status: Accepted
- Decision ID: D41

## Decision

Store only hashlib.sha256(key).hexdigest() of a merchant API key.

## Applies when

Code stores or verifies a merchant API key or another secret.
