"""Integration tests for adapters (using mocks for external services)."""

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from core.domain.entities.ddi import DDI
from core.ports.outbound.i_number_rotation import ASRSelectionResult
from tests.fixtures.safe_test_values import TEST_ONLY_CO_MOBILE


@pytest.mark.asyncio
async def test_asr_adapter_mock():
    """Test ASR adapter with a mocked aiohttp session."""
    from adapters.secondary.asr.asr_number_rotation import ASRNumberRotationAdapter

    mock_response = AsyncMock()
    mock_response.status = 200
    mock_response.json = AsyncMock(return_value={
        "phone_number_id": "pn_test_123",
        "phone_number": "[PHONE_REDACTED]",
        "region": "US-CA",
        "predicted_asr": 0.8523,
        "spam_reputation_score": 95,
        "current_load": 5,
        "max_load": 40,
        "daily_calls": 100,
        "status": "active",
        "jitter_ms": 1500,
        "selection_reason": "mode=thompson | TS=0.85",
    })
    mock_response.raise_for_status = MagicMock()
    mock_response.__aenter__ = AsyncMock(return_value=mock_response)
    mock_response.__aexit__ = AsyncMock(return_value=False)

    mock_session = MagicMock()
    mock_session.post = MagicMock(return_value=mock_response)

    adapter = ASRNumberRotationAdapter(
        asr_url="http://localhost:5000",
        session=mock_session,
        timeout_ms=500,
    )

    result = await adapter.get_optimal_number(
        agent_id="agent_123",
        destination="[PHONE_REDACTED]",
        region="US-CA",
    )

    assert result.ddi.phone_number_id == "pn_test_123"
    assert result.jitter_ms == 1500
    assert result.predicted_asr == pytest.approx(0.8523)
    mock_session.post.assert_called_once()


@pytest.mark.asyncio
async def test_elevenlabs_initiate_call_mock():
    """Test ElevenLabs adapter with a mocked aiohttp session."""
    from adapters.secondary.elevenlabs.elevenlabs_call_provider import ElevenLabsCallProvider

    mock_response = AsyncMock()
    mock_response.status = 200
    mock_response.json = AsyncMock(return_value={
        "success": True,
        "message": "Call initiated",
        "conversation_id": "conv_abc123",
        "sip_call_id": "sip_xyz789",
    })
    mock_response.raise_for_status = MagicMock()
    mock_response.__aenter__ = AsyncMock(return_value=mock_response)
    mock_response.__aexit__ = AsyncMock(return_value=False)

    mock_session = MagicMock()
    mock_session.post = MagicMock(return_value=mock_response)

    provider = ElevenLabsCallProvider(api_key="<REDACTED_LITERAL>", session=mock_session)

    result = await provider.initiate_call(
        agent_id="agent_123",
        phone_number_id="pn_456",
        to_number="[PHONE_REDACTED]",
        variables={"name": "John"},
    )

    assert result.success is True
    assert result.conversation_id == "conv_abc123"
    assert result.sip_call_id == "sip_xyz789"


def _make_mock_call():
    """Build an initiated Call entity for use-case tests."""
    from core.domain.entities.call import Call
    from core.domain.value_objects.call_status import CallStatus
    from core.domain.value_objects.phone_number import PhoneNumber
    from datetime import datetime, timezone

    return Call(
        id="call_1",
        campaign_id="camp_1",
        contact_id=1,
        phone_to=PhoneNumber(TEST_ONLY_CO_MOBILE),
        status=CallStatus.INITIATED,
        agent_id="agent_1",
        conversation_id="conv_123",
        initiated_at=datetime(2024, 6, 15, 10, 30, tzinfo=timezone.utc),
    )


def _make_use_case_mocks(mock_call):
    """Common mocks for the RecordCallOutcomeUseCase."""
    mock_repo = AsyncMock()
    mock_repo.get_by_conversation_id = AsyncMock(return_value=mock_call)
    mock_repo.mark_completed = AsyncMock()

    mock_audio = AsyncMock()
    mock_audio.upload_from_url = AsyncMock(return_value="gs://bucket/audio.mp3")

    mock_transcript = AsyncMock()
    mock_transcript.upload_transcript = AsyncMock(
        return_value="gs://bucket/transcript.json.gz"
    )

    mock_ml = AsyncMock()
    mock_ml.record_outcome = AsyncMock()

    return mock_repo, mock_audio, mock_transcript, mock_ml


def _amd_result(label: int, label_name: str, fallback: bool = False):
    from core.ports.outbound.i_machine_detector import MachineDetectionResult

    return MachineDetectionResult(
        label=label,
        label_name=label_name,
        confidence=0.9,
        probabilities={label: 0.9},
        fallback=fallback,
        rule_triggered="",
        latency_ms=30.0,
    )


@pytest.mark.asyncio
async def test_webhook_use_case_without_amd_is_backwards_compatible():
    """Use case must behave like the pre-AMD version when machine_detector=None."""
    from core.use_cases.record_call_outcome import RecordCallOutcomeUseCase

    mock_call = _make_mock_call()
    mock_repo, mock_audio, mock_transcript, mock_ml = _make_use_case_mocks(mock_call)

    use_case = RecordCallOutcomeUseCase(
        call_repo=mock_repo,
        audio_storage=mock_audio,
        transcript_storage=mock_transcript,
        ml_feature_recorder=mock_ml,
        machine_detector=None,  # <-- no AMD
    )

    await use_case.execute({
        "conversation_id": "conv_123",
        "transcript": [{"role": "agent", "text": "Hello"}, {"role": "user", "text": "Hi"}],
        "audio_url": "[URL_REDACTED]",
        "summary": "Good call",
        "metadata": {"duration_sec": 45.0, "disconnection_reason": "agent_hangup"},
    })

    mock_repo.mark_completed.assert_called_once()
    _, kwargs = mock_repo.mark_completed.call_args
    assert kwargs["status"] == "answered"  # legacy heuristic
    mock_audio.upload_from_url.assert_called_once()
    mock_transcript.upload_transcript.assert_called_once()
    mock_ml.record_outcome.assert_called_once()
    # Call entity AMD fields remain unset.
    assert mock_call.amd_label is None


@pytest.mark.asyncio
async def test_use_case_amd_human_marks_answered():
    """AMD label=0 (Human) → status 'answered'."""
    from core.use_cases.record_call_outcome import RecordCallOutcomeUseCase

    mock_call = _make_mock_call()
    mock_repo, mock_audio, mock_transcript, mock_ml = _make_use_case_mocks(mock_call)

    mock_amd = AsyncMock()
    mock_amd.classify_from_url = AsyncMock(
        return_value=_amd_result(0, "Human")
    )

    mock_bus = AsyncMock()
    mock_bus.publish = AsyncMock()

    use_case = RecordCallOutcomeUseCase(
        call_repo=mock_repo,
        audio_storage=mock_audio,
        transcript_storage=mock_transcript,
        ml_feature_recorder=mock_ml,
        machine_detector=mock_amd,
        event_bus=mock_bus,
    )

    await use_case.execute({
        "conversation_id": "conv_123",
        "audio_url": "[URL_REDACTED]",
        "metadata": {"duration_sec": 30.0},
    })

    _, kwargs = mock_repo.mark_completed.call_args
    assert kwargs["status"] == "answered"
    assert kwargs["outcome_data"]["amd"]["label"] == 0
    assert mock_call.amd_label == 0
    assert mock_call.amd_label_name == "Human"
    mock_bus.publish.assert_called_once()


@pytest.mark.asyncio
async def test_use_case_amd_voicemail_marks_voicemail():
    from core.use_cases.record_call_outcome import RecordCallOutcomeUseCase

    mock_call = _make_mock_call()
    mock_repo, mock_audio, mock_transcript, mock_ml = _make_use_case_mocks(mock_call)

    mock_amd = AsyncMock()
    mock_amd.classify_from_url = AsyncMock(
        return_value=_amd_result(2, "Voicemail")
    )

    use_case = RecordCallOutcomeUseCase(
        call_repo=mock_repo,
        audio_storage=mock_audio,
        transcript_storage=mock_transcript,
        ml_feature_recorder=mock_ml,
        machine_detector=mock_amd,
    )

    # Transcript suggests "answered" in the legacy heuristic → AMD must override.
    await use_case.execute({
        "conversation_id": "conv_123",
        "transcript": [{"role": "agent", "text": "X"}, {"role": "user", "text": "Y"}],
        "audio_url": "[URL_REDACTED]",
        "metadata": {"duration_sec": 30.0, "disconnection_reason": "agent_hangup"},
    })

    _, kwargs = mock_repo.mark_completed.call_args
    assert kwargs["status"] == "voicemail"


@pytest.mark.asyncio
async def test_use_case_amd_ivr_marks_no_answer():
    from core.use_cases.record_call_outcome import RecordCallOutcomeUseCase

    mock_call = _make_mock_call()
    mock_repo, mock_audio, mock_transcript, mock_ml = _make_use_case_mocks(mock_call)

    mock_amd = AsyncMock()
    mock_amd.classify_from_url = AsyncMock(return_value=_amd_result(3, "IVR"))

    use_case = RecordCallOutcomeUseCase(
        call_repo=mock_repo,
        audio_storage=mock_audio,
        transcript_storage=mock_transcript,
        ml_feature_recorder=mock_ml,
        machine_detector=mock_amd,
    )

    await use_case.execute({
        "conversation_id": "conv_123",
        "audio_url": "[URL_REDACTED]",
        "metadata": {"duration_sec": 5.0},
    })

    _, kwargs = mock_repo.mark_completed.call_args
    assert kwargs["status"] == "no_answer"


@pytest.mark.asyncio
async def test_use_case_amd_fallback_falls_back_to_heuristic():
    """When AMD returns a fallback result, the legacy heuristic must take over."""
    from core.use_cases.record_call_outcome import RecordCallOutcomeUseCase

    mock_call = _make_mock_call()
    mock_repo, mock_audio, mock_transcript, mock_ml = _make_use_case_mocks(mock_call)

    mock_amd = AsyncMock()
    mock_amd.classify_from_url = AsyncMock(
        return_value=_amd_result(0, "Human", fallback=True)  # <-- AMD failed
    )

    use_case = RecordCallOutcomeUseCase(
        call_repo=mock_repo,
        audio_storage=mock_audio,
        transcript_storage=mock_transcript,
        ml_feature_recorder=mock_ml,
        machine_detector=mock_amd,
    )

    # Empty transcript → legacy heuristic says "no_answer".
    await use_case.execute({
        "conversation_id": "conv_123",
        "transcript": [],
        "audio_url": "[URL_REDACTED]",
        "metadata": {"duration_sec": 0},
    })

    _, kwargs = mock_repo.mark_completed.call_args
    # AMD fallback → heuristic takes over → empty transcript → no_answer.
    assert kwargs["status"] == "no_answer"


@pytest.mark.asyncio
async def test_use_case_unknown_conversation_is_dropped():
    from core.use_cases.record_call_outcome import RecordCallOutcomeUseCase

    mock_repo = AsyncMock()
    mock_repo.get_by_conversation_id = AsyncMock(return_value=None)
    mock_repo.mark_completed = AsyncMock()

    use_case = RecordCallOutcomeUseCase(
        call_repo=mock_repo,
        audio_storage=AsyncMock(),
        transcript_storage=AsyncMock(),
        ml_feature_recorder=None,
    )

    await use_case.execute({"conversation_id": "conv_unknown"})

    mock_repo.mark_completed.assert_not_called()
