# Staging Rollback Plan

This rollback plan applies to a future staging sandbox only. It does not contain
secrets and does not authorize production changes.

## Application Rollback

- Stop accepting internal dry-run traffic.
- Restore the previous approved application image or revision.
- Verify `GET /internal/hyperion/readiness`.
- Confirm `dispatch_ready=false`.
- Confirm `provider_egress_enabled=false`.
- Confirm `live_dispatch_enabled=false`.

## Migration Rollback

- Roll back staging idempotency migration through the approved migration runner.
- Restore from the approved staging backup only with operational approval.
- Keep production untouched.
- Do not store dumps or rollback artifacts in this repository.

## Runtime Safeguards

- Disable internal endpoints if readiness reports blockers.
- Force provider egress false.
- Force live dispatch false.
- Keep internal endpoint mode dry-run-only.
- Re-run log redaction checks after rollback.

## Evidence

Capture rollback evidence in the operational ticket:

- revision before rollback;
- revision after rollback;
- readiness response summary;
- scan/test result summary;
- rollback owner confirmation.
