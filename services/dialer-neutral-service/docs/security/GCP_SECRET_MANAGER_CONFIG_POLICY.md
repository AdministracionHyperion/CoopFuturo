# GCP Secret Manager Config Policy

The H14 GCP policy accepts placeholder refs and disabled switches only. It
rejects anything that would require real GCP credentials, real project
selection, or network access.

## Allowed

- Placeholder project refs.
- Placeholder config refs.
- Placeholder credentials refs.
- Environment and service names.
- Audit flag as a planning signal.
- Disabled backend state.

## Rejected

- Network enabled.
- Backend enabled outside explicit test handling.
- Production backend enabled.
- Service account JSON.
- Private key material.
- Credential-like tokens.
- Sensitive credential paths.
- Raw credential fields.
- Real project IDs instead of refs.

## Current Decision

`future_gcp_secret_manager` is a backend name only. It is not implemented in
this repo. The default runtime remains `disabled`, and selecting the future GCP
backend does not enable provider egress or live calls.

H15 rehearses only fake test resolution. It does not permit real credentials,
service accounts, SDK calls, gcloud, provider egress or live calls.
