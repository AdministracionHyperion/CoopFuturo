# Secret Manager Backend Policy

The sanitized dialer treats Secret Manager backend selection as a policy
decision, not as runtime activation.

## Backends

| Backend | Status | Runtime Effect |
| --- | --- | --- |
| disabled | Default | Blocks resolution |
| future GCP Secret Manager | Skeleton only | Blocks real resolution |
| future AWS Secrets Manager | Not implemented | Blocks resolution |
| future Azure Key Vault | Not implemented | Blocks resolution |
| future GitHub environment secrets | Not implemented | Blocks resolution |
| future Doppler | Not implemented | Blocks resolution |
| future 1Password | Not implemented | Blocks resolution |
| future Vault | Not implemented | Blocks resolution |
| in-memory test | Tests and rehearsal only | Resolves synthetic `TEST_ONLY` material |

## Rules

- Disabled is the default.
- Future backends require config refs, but still remain unavailable until H16+.
- The H14 GCP skeleton remains unavailable for real runtime resolution.
- `in_memory_test` is rejected outside explicit test or rehearsal use.
- Production cannot use `in_memory_test`.
- Backend selection cannot enable provider egress.
- Backend selection cannot enable live calls.
- Readiness cannot expose values.

## Config Policy

Allowed config fields are backend, config ref, environment, project ref, and
account ref names. Raw credentials, private key blocks, token-like material,
service account JSON, and credential URLs are rejected.

The API key and GCP credentials still never enter Git, docs, CI config, issue
text, PR text, ChatGPT/Codex, logs, or templates.
