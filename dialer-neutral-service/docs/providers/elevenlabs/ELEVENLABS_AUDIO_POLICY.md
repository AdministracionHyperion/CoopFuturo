# ElevenLabs Audio Policy

## Default State

Audio capture and audio access are NO-GO. PROVIDER-AUTO-14 did not access audio, did not record, and
did not use a webhook.

## Future Approval Required

Audio capture or retrieval can only be considered in a future loop after the operator types exactly:

`APPROVE_AUDIO_CAPTURE_FOR_CONTROLLED_PILOT`

This is not recommended until compliance approval is complete.

## Requirements Before Any Approval

- Compliance owner approval.
- Explicit consent language.
- Private storage location and retention limit.
- Deletion/rollback owner.
- No repository storage of audio or recording URLs.
- No audio download through ad hoc terminals or CI.

## Prohibited

- Recording by default.
- Audio URL persistence in repo evidence.
- Audio blob/base64 persistence.
- Audio download or playback during default operations.
- Audio attachment to GitHub, ChatGPT, PRs, issues, or logs.
