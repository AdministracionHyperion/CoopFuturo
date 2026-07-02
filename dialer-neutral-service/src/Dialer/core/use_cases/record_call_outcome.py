"""Use case: record the outcome of a completed call (webhook handler).

The use case integrates the AMD (Answering Machine Detection) service to
classify each call's audio into 5 categories, enabling much richer
retry/scheduling decisions than the legacy transcript-based heuristic.

Flow:
    1. Upload audio + transcript to GCS in parallel.
    2. Classify first ``amd_max_audio_seconds`` via the AMD microservice.
    3. Derive ``CallStatus`` from the AMD label (fallback to heuristic if AMD fails).
    4. Persist the call outcome including AMD metadata in ``outcome_data``.
    5. Publish ``CallClassified`` event for downstream consumers (RetryManager, ML).

Backwards compatible: if ``machine_detector=None`` is passed, behaves exactly
like the pre-AMD implementation (transcript heuristic only).
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Optional

from core.domain.post_call import sanitize_post_call_outcome
from core.domain.events import CallClassified
from core.ports.outbound.i_audio_storage import IAudioStorage
from core.ports.outbound.i_call_repository import ICallRepository
from core.ports.outbound.i_feedback_publisher import IFeedbackPublisher
from core.ports.outbound.i_machine_detector import (
    IMachineDetector,
    MachineDetectionResult,
)
from core.ports.outbound.i_transcript_storage import ITranscriptStorage

logger = logging.getLogger(__name__)


# AMD label → Dialer CallStatus string mapping.
#
# Why IVR → no_answer: our current flow does not route IVRs — we treat them
# as an unsuccessful attempt (same as silence). Retry logic may route them
# differently via the CallClassified event.
_AMD_TO_STATUS: dict[int, str] = {
    0: "answered",       # Human
    1: "voicemail",      # Machine (long recorded message)
    2: "voicemail",      # Voicemail (beep detected)
    3: "no_answer",      # IVR
    4: "no_answer",      # SilenceTone
}


# AMD numeric label → ASR feedback string. The ASR uses a different
# vocabulary ("silence" vs our "silencetone", lowercase) so we translate
# once here instead of sprinkling ifs around.
_AMD_LABEL_TO_FEEDBACK: dict[int, str] = {
    0: "human",
    1: "machine",
    2: "voicemail",
    3: "ivr",
    4: "silence",
}


# Dialer CallStatus → ASR outcome. Note the Dialer has a couple of
# statuses the rotator doesn't care about (``compliance_skip``,
# ``dnc_skip``); those return ``None`` and we skip publishing.
_STATUS_TO_FEEDBACK_OUTCOME: dict[str, str] = {
    "answered":  "answered",
    "completed": "answered",   # 'completed' means the bot finished cleanly
    "voicemail": "voicemail",
    "no_answer": "no_answer",
    "failed":    "failed",
}


class RecordCallOutcomeUseCase:
    """Process post-call webhook and persist the outcome.

    If an ``IMachineDetector`` is provided AND the webhook payload contains
    an ``audio_url``, the use case will:
        1. Classify the first few seconds of audio via AMD.
        2. Derive the ``CallStatus`` from the AMD label.
        3. Enrich the Call entity with AMD metadata.
        4. Publish a ``CallClassified`` domain event.

    If the detector is absent, None, or fails, the use case falls back to
    the transcript-based heuristic (same behavior as before integration).
    """

    def __init__(
        self,
        call_repo: ICallRepository,
        audio_storage: Optional[IAudioStorage] = None,
        transcript_storage: Optional[ITranscriptStorage] = None,
        ml_feature_recorder: Any = None,
        machine_detector: Optional[IMachineDetector] = None,
        event_bus: Any = None,
        amd_max_audio_seconds: int = 3,
        feedback_publisher: Optional[IFeedbackPublisher] = None,
    ):
        self._call_repo = call_repo
        # Storages / recorder / publisher / detector are all optional --
        # this lets the use case run in local dev without GCS credentials,
        # without the ML pipeline, and without the rotator. Every branch
        # below guards on the relevant attribute before calling it.
        self._audio = audio_storage
        self._transcript = transcript_storage
        self._ml = ml_feature_recorder
        self._amd = machine_detector
        self._event_bus = event_bus
        self._amd_max_audio_seconds = amd_max_audio_seconds
        self._feedback = feedback_publisher

    async def execute(self, webhook_payload: dict[str, Any]) -> None:
        conversation_id = webhook_payload["conversation_id"]

        call = await self._call_repo.get_by_conversation_id(conversation_id)
        if not call:
            logger.warning(
                "Webhook for unknown conversation_id=%s — dropping", conversation_id
            )
            return

        existing_duration = float(call.duration_sec or 0)
        existing_status = call.status.value if call.status else "initiated"
        duration = (
            webhook_payload.get("metadata", {}).get("duration_sec")
            or webhook_payload.get("metadata", {}).get("call_duration_secs")
            or 0
        )
        if not duration and existing_duration > 0:
            duration = existing_duration
        audio_url = webhook_payload.get("audio_url")
        audio_b64 = webhook_payload.get("audio_b64")
        transcript = webhook_payload.get("transcript")

        # --- Run AMD + audio upload + transcript upload in parallel ----
        # Storages are optional: in dev without GCS credentials ``self._audio``
        # and ``self._transcript`` are ``None`` and we simply skip the upload.
        tasks: list = []
        if audio_url and self._audio is not None:
            tasks.append(self._audio.upload_from_url(conversation_id, audio_url))
        if transcript and self._transcript is not None:
            tasks.append(
                self._transcript.upload_transcript(conversation_id, transcript)
            )

        # EL's ``post_call_audio`` webhook embeds the whole recording as a
        # base64 MP3 (``full_audio``) instead of a remote URL. When we see
        # it we hand it directly to the AMD adapter's b64 entrypoint; the
        # adapter itself trims to ``max_seconds`` before forwarding.
        amd_task: Optional[asyncio.Task] = None
        if self._amd and audio_b64:
            amd_task = asyncio.create_task(
                self._amd.classify_from_b64_mp3(
                    audio_b64=audio_b64,
                    max_seconds=self._amd_max_audio_seconds,
                )
            )
        elif self._amd and audio_url:
            amd_task = asyncio.create_task(
                self._amd.classify_from_url(
                    audio_url=audio_url,
                    max_seconds=self._amd_max_audio_seconds,
                )
            )

        results = await asyncio.gather(*tasks, return_exceptions=True) if tasks else []
        audio_gcs = (
            results[0]
            if results and not isinstance(results[0], Exception)
            else None
        )
        transcript_gcs = (
            results[1]
            if len(results) > 1 and not isinstance(results[1], Exception)
            else None
        )

        amd_result: Optional[MachineDetectionResult] = None
        if amd_task is not None:
            try:
                amd_result = await amd_task
                call.mark_classified(
                    label=amd_result.label,
                    label_name=amd_result.label_name,
                    confidence=amd_result.confidence,
                    rule_triggered=amd_result.rule_triggered,
                    was_fallback=amd_result.fallback,
                    latency_ms=amd_result.latency_ms,
                )
            except Exception as e:  # noqa: BLE001 — defensive
                logger.warning("AMD classification task raised: %s", e)
                amd_result = None

        # --- Determine final status ------------------------------------
        status = self._determine_status(webhook_payload, amd_result)

        # --- Build outcome_data with AMD metadata preserved ------------
        sanitized_payload = sanitize_post_call_outcome(webhook_payload)
        outcome_data = sanitize_post_call_outcome(call.outcome_data or {})
        outcome_data.update(sanitized_payload)
        if "metadata" in sanitized_payload:
            merged_metadata = dict(outcome_data.get("metadata") or {})
            merged_metadata.update(sanitized_payload.get("metadata") or {})
            outcome_data["metadata"] = merged_metadata
        if amd_result is not None:
            outcome_data["amd"] = {
                "label": amd_result.label,
                "label_name": amd_result.label_name,
                "confidence": amd_result.confidence,
                "probabilities": amd_result.probabilities,
                "fallback": amd_result.fallback,
                "rule_triggered": amd_result.rule_triggered,
                "latency_ms": amd_result.latency_ms,
            }

        if (
            status == "no_answer"
            and existing_status in {"answered", "completed", "voicemail"}
            and existing_duration > 0
        ):
            status = existing_status

        await self._call_repo.mark_completed(
            conversation_id=conversation_id,
            status=status,
            duration_sec=duration,
            audio_gcs_url=audio_gcs or call.audio_gcs_url,
            transcript_gcs_url=transcript_gcs or call.transcript_gcs_url,
            summary=webhook_payload.get("summary") or call.transcript_summary,
            outcome_data=outcome_data,
        )

        # --- Publish domain event --------------------------------------
        if self._event_bus and amd_result is not None:
            try:
                await self._event_bus.publish(
                    CallClassified(
                        call_id=call.id,
                        campaign_id=call.campaign_id,
                        conversation_id=conversation_id,
                        amd_label=amd_result.label,
                        amd_label_name=amd_result.label_name,
                        confidence=amd_result.confidence,
                        rule_triggered=amd_result.rule_triggered,
                        was_fallback=amd_result.fallback,
                        latency_ms=amd_result.latency_ms,
                    )
                )
            except Exception as e:  # noqa: BLE001
                logger.warning("Event bus publish CallClassified failed: %s", e)

        # --- Feed ML feature recorder ----------------------------------
        if self._ml and call.initiated_at:
            try:
                await self._ml.record_outcome(
                    hour=call.initiated_at.hour,
                    weekday=call.initiated_at.weekday(),
                    status=status,
                    duration=duration,
                    campaign_id=call.campaign_id,
                )
            except Exception as e:  # noqa: BLE001
                logger.warning("ML feature recorder failed: %s", e)

        # --- Tell the DDI rotator how the call went --------------------
        # Best-effort: the publisher already swallows transport errors,
        # but we still wrap the call to be safe against mapping bugs.
        # Skip when ddi_number is missing (e.g. compliance_skip / dnc_skip
        # never had a DDI assigned in the first place).
        if (
            self._feedback is not None
            and call.ddi_number
            and status in _STATUS_TO_FEEDBACK_OUTCOME
        ):
            try:
                amd_label_str = (
                    _AMD_LABEL_TO_FEEDBACK.get(amd_result.label)
                    if amd_result is not None
                    else None
                )
                await self._feedback.publish(
                    phone_number=call.ddi_number,
                    agent_id=call.agent_id,
                    outcome=_STATUS_TO_FEEDBACK_OUTCOME[status],  # type: ignore[arg-type]
                    destination=str(call.phone_to) if call.phone_to else None,
                    amd_label=amd_label_str,  # type: ignore[arg-type]
                    duration_sec=int(duration) if duration else None,
                )
            except Exception as e:  # noqa: BLE001
                logger.warning("Feedback publisher failed: %s", e)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _determine_status(
        payload: dict[str, Any],
        amd_result: Optional[MachineDetectionResult] = None,
    ) -> str:
        """Derive the Dialer CallStatus string.

        Priority:
            1. AMD label (when available AND not a fallback result).
            2. Transcript-based heuristic (legacy behaviour).
        """
        if amd_result is not None and not amd_result.fallback:
            mapped = _AMD_TO_STATUS.get(amd_result.label)
            if mapped is not None:
                return mapped

        transcript = payload.get("transcript", [])
        metadata = payload.get("metadata", {})

        if not transcript:
            return "no_answer"
        if len(transcript) <= 1:
            return "voicemail"
        if metadata.get("disconnection_reason") == "agent_hangup":
            return "answered"
        return "answered"
