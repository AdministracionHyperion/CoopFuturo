"""AMD (Answering Machine Detection) HTTP Adapter.

Consumes the AMD microservice (FastAPI) to classify call audio in real-time.

Real endpoints:
    POST /detect  — Body: {audio_b64, sample_rate} → label 0-4
    GET  /health  — Health check

Audio pipeline:
    ElevenLabs audio URL (MP3/WAV)
        ↓ aiohttp download (with size cap)
        ↓ optional trim to max_seconds via soundfile (if installed)
        ↓ WAV base64 encode
        ↓ POST /detect
        ↓ MachineDetectionResult

Defensive design:
    This adapter NEVER raises on AMD backend failures. It always returns a
    safe-fallback Human result so the Dialer pipeline never loses a call
    because the AMD service is down, slow, or returning garbage.
"""

from __future__ import annotations

import asyncio
import base64
import io
import logging
import time
from typing import Any, Optional

import aiohttp

from core.ports.outbound.i_machine_detector import (
    AMD_LABELS,
    IMachineDetector,
    MachineDetectionResult,
    safe_fallback,
)

logger = logging.getLogger(__name__)


# Hard cap on how many bytes we download from a remote audio URL.
# 3 seconds of 8 kHz mono 16-bit PCM WAV ≈ 48 KB. Even an MP3 at 128 kbps
# for 30 seconds is ~480 KB. We cap at 5 MB which is generous for any
# telephony-grade recording while preventing OOM from malicious URLs.
_DEFAULT_MAX_BYTES = 5 * 1024 * 1024


class AMDHttpClient(IMachineDetector):
    """HTTP client for the AMD microservice."""

    def __init__(
        self,
        amd_url: str,
        session: aiohttp.ClientSession,
        timeout_ms: int = 2500,
        max_retries: int = 2,
        max_audio_bytes: int = _DEFAULT_MAX_BYTES,
        enabled: bool = True,
    ):
        self._url = amd_url.rstrip("/")
        self._session = session
        self._timeout = aiohttp.ClientTimeout(total=timeout_ms / 1000)
        self._health_timeout = aiohttp.ClientTimeout(total=1.0)
        self._max_retries = max_retries
        self._max_audio_bytes = max_audio_bytes
        self._enabled = enabled

    async def classify(
        self,
        audio_b64: str,
        sample_rate: int = 8000,
    ) -> MachineDetectionResult:
        if not self._enabled:
            logger.debug("AMD disabled via config — returning Human fallback")
            return safe_fallback(reason="AMD_DISABLED")

        t0 = time.monotonic()
        last_error: Optional[Exception] = None

        for attempt in range(self._max_retries + 1):
            try:
                async with self._session.post(
                    f"{self._url}/detect",
                    json={"audio_b64": audio_b64, "sample_rate": sample_rate},
                    timeout=self._timeout,
                ) as resp:
                    if resp.status >= 500:
                        # Server error → retry
                        body_text = await resp.text()
                        last_error = RuntimeError(
                            f"AMD {resp.status}: {body_text[:200]}"
                        )
                        if attempt < self._max_retries:
                            await asyncio.sleep(0.1 * (attempt + 1))
                            continue
                        break

                    resp.raise_for_status()
                    data = await resp.json()
                    return self._parse_response(data)

            except (aiohttp.ClientError, asyncio.TimeoutError) as e:
                last_error = e
                if attempt < self._max_retries:
                    await asyncio.sleep(0.1 * (attempt + 1))
                    continue
                break
            except Exception as e:  # noqa: BLE001 — defensive on purpose
                last_error = e
                break

        latency = (time.monotonic() - t0) * 1000
        logger.warning(
            "AMD classify failed after %d attempts (%.0fms) — fallback Human: %s",
            self._max_retries + 1,
            latency,
            last_error,
        )
        return safe_fallback(reason="AMD_UNAVAILABLE", latency_ms=latency)

    async def classify_from_url(
        self,
        audio_url: str,
        max_seconds: int = 3,
        sample_rate: int = 8000,
    ) -> MachineDetectionResult:
        if not self._enabled:
            return safe_fallback(reason="AMD_DISABLED")

        t0 = time.monotonic()

        try:
            audio_bytes = await self._download_audio(audio_url)
        except Exception as e:  # noqa: BLE001 — defensive
            latency = (time.monotonic() - t0) * 1000
            logger.warning(
                "AMD: failed to download audio from %s: %s — fallback Human",
                audio_url,
                e,
            )
            return safe_fallback(reason="AMD_DOWNLOAD_FAILED", latency_ms=latency)

        return await self._classify_bytes(audio_bytes, max_seconds, sample_rate)

    async def classify_from_b64_mp3(
        self,
        audio_b64: str,
        max_seconds: int = 3,
        sample_rate: int = 8000,
    ) -> MachineDetectionResult:
        """Classify audio arriving as a base64-encoded MP3 (ElevenLabs shape).

        ElevenLabs' ``post_call_audio`` webhook embeds the full recording
        directly in the JSON body as base64 MP3 (``full_audio`` field).
        This method decodes it, trims to ``max_seconds`` via ``soundfile``
        and routes the resulting WAV to the AMD microservice.
        """
        if not self._enabled:
            return safe_fallback(reason="AMD_DISABLED")
        try:
            audio_bytes = base64.b64decode(audio_b64)
        except Exception as e:  # noqa: BLE001 — defensive
            logger.warning("AMD: invalid base64 audio payload: %s", e)
            return safe_fallback(reason="AMD_BAD_B64")
        return await self._classify_bytes(audio_bytes, max_seconds, sample_rate)

    async def _classify_bytes(
        self,
        audio_bytes: bytes,
        max_seconds: int,
        sample_rate: int,
    ) -> MachineDetectionResult:
        """Shared tail for both ``classify_from_url`` and
        ``classify_from_b64_mp3``: trim to ``max_seconds``, convert to WAV
        at ``sample_rate``, forward to the AMD microservice."""
        try:
            wav_bytes, effective_sr = _trim_and_convert_to_wav(
                audio_bytes, max_seconds=max_seconds, target_sr=sample_rate
            )
        except Exception as e:  # noqa: BLE001
            # Trimming failed (soundfile not installed, unsupported codec, etc.)
            # Fall back to sending the raw bytes — AMD will do its best.
            logger.debug("AMD: audio trim/convert unavailable (%s) — sending raw bytes", e)
            wav_bytes = audio_bytes
            effective_sr = sample_rate

        audio_b64 = base64.b64encode(wav_bytes).decode("ascii")
        return await self.classify(audio_b64, sample_rate=effective_sr)

    async def health(self) -> bool:
        try:
            async with self._session.get(
                f"{self._url}/health",
                timeout=self._health_timeout,
            ) as resp:
                return resp.status == 200
        except Exception:  # noqa: BLE001
            return False

    # ---------------------------------------------------------------
    # Helpers
    # ---------------------------------------------------------------

    async def _download_audio(self, url: str) -> bytes:
        """Download audio with a hard byte cap to avoid OOM."""
        async with self._session.get(
            url,
            timeout=aiohttp.ClientTimeout(total=5.0),
        ) as resp:
            resp.raise_for_status()
            buf = bytearray()
            async for chunk in resp.content.iter_chunked(64 * 1024):
                buf.extend(chunk)
                if len(buf) > self._max_audio_bytes:
                    logger.debug(
                        "AMD: audio download hit byte cap of %d bytes — truncating",
                        self._max_audio_bytes,
                    )
                    break
            return bytes(buf)

    @staticmethod
    def _parse_response(data: dict[str, Any]) -> MachineDetectionResult:
        label = int(data.get("label", 0))
        label_name = data.get("label_name") or AMD_LABELS.get(label, "Human")
        probs_raw = data.get("probabilities", {}) or {}
        # FastAPI returns dict keys as strings in JSON — normalize to int.
        probs = {int(k): float(v) for k, v in probs_raw.items()}

        return MachineDetectionResult(
            label=label,
            label_name=label_name,
            confidence=float(data.get("confidence", 0.0)),
            probabilities=probs,
            fallback=bool(data.get("fallback", False)),
            rule_triggered=str(data.get("rule_triggered", "")),
            latency_ms=float(data.get("latency_ms", 0.0)),
        )


def _trim_and_convert_to_wav(
    audio_bytes: bytes,
    max_seconds: int,
    target_sr: int,
) -> tuple[bytes, int]:
    """Trim audio to ``max_seconds`` and normalise to mono WAV at target_sr.

    Uses ``soundfile`` if available. If not installed, raises ImportError and
    the caller falls back to sending raw bytes.

    Returns:
        (wav_bytes, effective_sample_rate)
    """
    try:
        import numpy as np
        import soundfile as sf
    except ImportError as e:
        raise ImportError(
            "soundfile is not installed — add it to requirements.txt to enable "
            "audio trimming in the AMD adapter"
        ) from e

    with io.BytesIO(audio_bytes) as src:
        data, sr = sf.read(src, dtype="float32", always_2d=False)

    # Downmix to mono
    if getattr(data, "ndim", 1) > 1:
        data = data.mean(axis=1)

    # Trim
    max_samples = int(max_seconds * sr)
    if len(data) > max_samples:
        data = data[:max_samples]

    # Resample if needed (simple linear interp — we do NOT want librosa here,
    # its resample is high quality but adds ~1s of startup cost per call).
    if sr != target_sr:
        import numpy as np  # noqa: F811 — available from above
        n_out = int(len(data) * target_sr / sr)
        if n_out > 0:
            x_old = np.linspace(0, 1, num=len(data), endpoint=False)
            x_new = np.linspace(0, 1, num=n_out, endpoint=False)
            data = np.interp(x_new, x_old, data).astype("float32")
        sr = target_sr

    out = io.BytesIO()
    sf.write(out, data, sr, format="WAV", subtype="PCM_16")
    return out.getvalue(), sr
