# ADR-60: API keys are stored with scrypt

- Status: Accepted
- Decision ID: D60
- Supersedes: ADR-41

## Decision

Hash merchant API keys with hashlib.scrypt and a per-key salt. Plain SHA-256 is too fast to resist offline guessing and must not be used for keys.

## Applies when

Code stores or verifies a merchant API key or another secret.
