# Telyaco SIP Trunk Validation Plan Without Register

## Status

Planning only. No SIP register, SIP authentication, provider mutation, or live call is authorized.

## Allowed Pre-Register Checks

- Confirm that Telyaco metadata has been captured through an approved private path.
- Confirm that the domain is redacted in evidence.
- Confirm whether DNS resolution was attempted, using redacted results only.
- Confirm that SIP username and password values are not stored or committed.

## Prohibited Checks

- SIP REGISTER.
- SIP authentication.
- SIP INVITE.
- Provider outbound-call.
- Live calls.
- Writing SIP secrets to Git.

## Future Gate

A future telecom validation loop must explicitly authorize SIP scope, secret handling, and whether
REGISTER/auth is allowed before any network authentication attempt.
