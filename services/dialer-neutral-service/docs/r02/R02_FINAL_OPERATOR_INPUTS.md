# R02 Final Operator Inputs

The remaining R02 work should request sensitive values once, at execution time, through a private
terminal. Do not put these values in Git, chat, PRs or docs.

Required only when the corresponding loop starts:

- Twilio Account SID and Auth Token for read-only verification or controlled pilot metadata.
- ElevenLabs API key for provider-side agent, phone or handoff verification/mutation.
- Approved human handoff destination if persistent `transfer_to_number` is enabled.
- Approved pilot caller number and call window.
- Google Calendar OAuth/client inputs for staging calendar sync.
- Sanitized CEDCO RAG source documents to upload from the platform dashboard.

R02 provider tooling asks sensitive terminal prompts in Spanish and keeps those inputs session-only.

Still separate gates:

- `APPROVE_TWILIO_INBOUND_NUMBER_OPERATIONAL_PILOT`
- `APPROVE_PROVIDER_HANDOFF_TARGET_PERSISTENT_ENABLEMENT`
- `APPROVE_GOOGLE_CALENDAR_OAUTH_STAGING`
- `APPROVE_TRANSCRIPT_QA_FOR_CONTROLLED_PILOT`
- `APPROVE_AUDIO_CAPTURE_FOR_CONTROLLED_PILOT`
