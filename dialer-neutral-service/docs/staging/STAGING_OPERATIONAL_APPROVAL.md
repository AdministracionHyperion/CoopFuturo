# Staging Operational Approval

Staging sandbox work requires explicit approval before deployment or migration.

## Required Approvers

- Engineering owner.
- Security owner.
- Operations owner.
- Product owner.
- Rollback owner.
- Monitoring owner.

## Approval Topics

- Go/no-go decision for dry-run staging.
- Idempotency migration review.
- Secret/config reference readiness.
- Rollback plan readiness.
- Monitoring and alerting readiness.
- Confirmation that live calls remain no-go.
- Confirmation that provider egress remains no-go.

## Evidence

Approval evidence should include:

- commit or release candidate;
- CI run;
- scan results;
- test results;
- readiness expected response;
- rollback plan link;
- migration checklist link.

No approval may be based on secret values in this repository.
