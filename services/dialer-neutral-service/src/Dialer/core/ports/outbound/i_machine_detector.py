"""Interface for the Answering Machine Detection (AMD) service.

The AMD service classifies call audio into 5 categories within <=3 seconds,
allowing the Dialer to decide the correct post-call outcome and retry policy.

Categories (label):
    0 = Human         — real person answered
    1 = Machine       — long recorded message (>2.5s continuous)
    2 = Voicemail     — voicemail box with 800-1200 Hz beep
    3 = IVR           — interactive voice response (DTMF tones)
    4 = SilenceTone   — silence, hold tone or dead line
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, Optional


# Canonical label → name mapping. Kept in sync with AMD-main/app/__init__.py
AMD_LABELS: Dict[int, str] = {
    0: "Human",
    1: "Machine",
    2: "Voicemail",
    3: "IVR",
    4: "SilenceTone",
}


@dataclass
class MachineDetectionResult:
    """Outcome of classifying a single audio sample."""

    label: int
    label_name: str
    confidence: float
    probabilities: Dict[int, float] = field(default_factory=dict)
    fallback: bool = False
    rule_triggered: str = ""
    latency_ms: float = 0.0

    @property
    def is_human(self) -> bool:
        return self.label == 0

    @property
    def is_voicemail_like(self) -> bool:
        """Machine, Voicemail are both 'no human answered'."""
        return self.label in (1, 2)

    @property
    def is_ivr(self) -> bool:
        return self.label == 3

    @property
    def is_silence(self) -> bool:
        return self.label == 4


class IMachineDetector(ABC):
    """Port for the AMD microservice.

    Adapters implementing this port must never raise on AMD failures: they
    should return a safe-default result (``label=0`` Human, ``fallback=True``)
    so the calling pipeline never loses a call because of an AMD backend error.
    """

    @abstractmethod
    async def classify(
        self,
        audio_b64: str,
        sample_rate: int = 8000,
    ) -> MachineDetectionResult:
        """Classify an audio blob already in base64.

        Args:
            audio_b64: WAV audio encoded as base64 string.
            sample_rate: Sample rate in Hz (defaults to 8000 — telephony standard).

        Returns:
            MachineDetectionResult with the predicted label and metadata.
            Never raises: on any error returns a fallback Human result.
        """
        ...

    @abstractmethod
    async def classify_from_url(
        self,
        audio_url: str,
        max_seconds: int = 3,
        sample_rate: int = 8000,
    ) -> MachineDetectionResult:
        """Download audio from a URL, trim to ``max_seconds`` and classify.

        Args:
            audio_url: HTTP(S) URL pointing to a WAV/MP3/OGG audio file.
            max_seconds: Maximum seconds to send to the AMD (defaults to 3,
                matching the AMD service design window).
            sample_rate: Target sample rate for resampling before sending.

        Returns:
            MachineDetectionResult with the predicted label and metadata.
            Never raises: on any error returns a fallback Human result.
        """
        ...

    async def classify_from_b64_mp3(
        self,
        audio_b64: str,
        max_seconds: int = 3,
        sample_rate: int = 8000,
    ) -> MachineDetectionResult:
        """Classify audio arriving as a base64-encoded MP3 blob.

        Concrete adapters should override with their own in-process
        decode+trim. The default below is a no-op passthrough to
        ``classify`` which is fine for tests and for backends that
        accept MP3 directly.

        Args:
            audio_b64: base64-encoded MP3 bytes.
            max_seconds: seconds to trim to before classifying.
            sample_rate: target sample rate for resampling.
        """
        return await self.classify(audio_b64, sample_rate=sample_rate)

    @abstractmethod
    async def health(self) -> bool:
        """Return True if the AMD backend responded healthy within a short timeout."""
        ...


def safe_fallback(reason: str = "fallback", latency_ms: float = 0.0) -> MachineDetectionResult:
    """Build a safe Human-fallback result used when the AMD backend fails."""
    return MachineDetectionResult(
        label=0,
        label_name=AMD_LABELS[0],
        confidence=1.0,
        probabilities={0: 1.0, 1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0},
        fallback=True,
        rule_triggered=reason,
        latency_ms=latency_ms,
    )
