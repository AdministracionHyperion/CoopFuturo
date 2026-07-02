# ElevenLabs Stop Procedure

## Kill Switch State

General provider egress and live calls remain false. The primary kill switch is to keep those gates
disabled in staging/runtime config.

## Manual Stop Procedure

Use this procedure for any controlled D02 provider test window:

1. Stop initiating new calls immediately.
2. Confirm no batch or campaign job is running.
3. Confirm provider egress remains disabled in application readiness.
4. Confirm live calls remain disabled in application readiness.
5. Record a sanitized incident note without phone numbers, provider IDs, transcript, or audio.
6. If a public webhook exists in a future loop, disable route exposure or secret validation acceptance
   according to the approved webhook rollback plan.
7. Require a new human approval loop before any further provider call.

## D02-AUTO-23 Durable Webhook Stop

For the current real provider failure-event webhook, stop in this order:

1. Disable provider webhook delivery for the staging agent.
2. Disable the public staging route.
3. Disable dialer public/real provider webhook processing flags.
4. Keep provider egress and live dispatch disabled.
5. Verify staging health.
6. Preserve only sanitized evidence.

The durable event store must not be rolled back destructively during a normal stop. Any destructive
data operation requires a separate approved incident loop.

## Hard Stop Conditions

- Wrong recipient.
- Agent speaks wrong language.
- User declines participation.
- Recording, transcript, audio, or webhook activates unexpectedly.
- Provider response indicates batch, campaign, retry, or unexpected egress.
- Any secret or phone number appears in logs or evidence.

## Verification Commands

Final staging checks must continue to show provider egress and live calls false:

```powershell
ssh -i "$HOME\.ssh\hyperion_contabo_audit_ed25519" -p 22 root@144.91.100.31 "bash /opt/hyperion-staging/scripts/hyperion-staging-status.sh"
ssh -i "$HOME\.ssh\hyperion_contabo_audit_ed25519" -p 22 root@144.91.100.31 "bash /opt/hyperion-staging/scripts/hyperion-staging-validate-dialer.sh"
ssh -i "$HOME\.ssh\hyperion_contabo_audit_ed25519" -p 22 root@144.91.100.31 "bash /opt/hyperion-staging/scripts/hyperion-staging-validate-platform-to-dialer.sh"
```
