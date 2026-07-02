"""Unit tests for the AMD HTTP adapter.

Focus: the adapter must never raise on backend failures and must always
return a ``MachineDetectionResult`` (the safe fallback when anything goes
wrong). This is the contract the use case relies on.
"""

from __future__ import annotations

import asyncio
import base64
import pytest
from unittest.mock import AsyncMock, MagicMock

from adapters.secondary.amd.amd_http_client import AMDHttpClient
from core.ports.outbound.i_machine_detector import (
    AMD_LABELS,
    MachineDetectionResult,
    safe_fallback,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _mock_post_response(status: int, json_body: dict | None = None):
    """Build an async context-manager mock that emulates aiohttp's session.post."""
    mock_response = AsyncMock()
    mock_response.status = status
    mock_response.json = AsyncMock(return_value=json_body or {})
    mock_response.text = AsyncMock(return_value="")
    if status >= 400:
        def _raise_for_status():
            raise RuntimeError(f"HTTP {status}")
        mock_response.raise_for_status = MagicMock(side_effect=_raise_for_status)
    else:
        mock_response.raise_for_status = MagicMock()
    mock_response.__aenter__ = AsyncMock(return_value=mock_response)
    mock_response.__aexit__ = AsyncMock(return_value=False)
    return mock_response


def _mock_get_response(status: int, body_bytes: bytes = b""):
    """Build an async context-manager mock that emulates aiohttp session.get
    with streaming iter_chunked support."""
    async def iter_chunked(chunk_size):
        for i in range(0, len(body_bytes), chunk_size):
            yield body_bytes[i : i + chunk_size]

    mock_response = AsyncMock()
    mock_response.status = status
    mock_response.content = MagicMock()
    mock_response.content.iter_chunked = iter_chunked
    if status >= 400:
        def _raise_for_status():
            raise RuntimeError(f"HTTP {status}")
        mock_response.raise_for_status = MagicMock(side_effect=_raise_for_status)
    else:
        mock_response.raise_for_status = MagicMock()
    mock_response.__aenter__ = AsyncMock(return_value=mock_response)
    mock_response.__aexit__ = AsyncMock(return_value=False)
    return mock_response


def _success_payload(label: int = 0) -> dict:
    return {
        "label": label,
        "label_name": AMD_LABELS[label],
        "confidence": 0.95,
        "probabilities": {"0": 0.95, "1": 0.01, "2": 0.01, "3": 0.02, "4": 0.01},
        "fallback": False,
        "rule_triggered": "",
        "latency_ms": 45.0,
    }


# ---------------------------------------------------------------------------
# classify()
# ---------------------------------------------------------------------------


class TestClassify:
    @pytest.mark.asyncio
    async def test_success_returns_parsed_result(self):
        session = MagicMock()
        session.post = MagicMock(return_value=_mock_post_response(200, _success_payload(label=1)))

        client = AMDHttpClient("http://amd:8000", session)
        result = await client.classify("fake_b64")

        assert isinstance(result, MachineDetectionResult)
        assert result.label == 1
        assert result.label_name == "Machine"
        assert result.confidence == 0.95
        assert result.fallback is False
        # Probabilities dict keys coerced from str → int.
        assert result.probabilities[0] == pytest.approx(0.95)
        assert all(isinstance(k, int) for k in result.probabilities.keys())

    @pytest.mark.asyncio
    async def test_disabled_returns_fallback_without_call(self):
        session = MagicMock()
        session.post = MagicMock()

        client = AMDHttpClient("http://amd:8000", session, enabled=False)
        result = await client.classify("fake_b64")

        assert result.fallback is True
        assert result.label == 0
        assert result.rule_triggered == "AMD_DISABLED"
        session.post.assert_not_called()

    @pytest.mark.asyncio
    async def test_timeout_returns_fallback(self):
        session = MagicMock()
        session.post = MagicMock(side_effect=asyncio.TimeoutError())

        client = AMDHttpClient("http://amd:8000", session, max_retries=0)
        result = await client.classify("fake_b64")

        assert result.fallback is True
        assert result.label == 0
        assert result.rule_triggered == "AMD_UNAVAILABLE"

    @pytest.mark.asyncio
    async def test_server_error_retries_then_falls_back(self):
        # Return HTTP 503 twice (max_retries=1 → 2 attempts total)
        session = MagicMock()
        session.post = MagicMock(side_effect=[
            _mock_post_response(503),
            _mock_post_response(503),
        ])

        client = AMDHttpClient("http://amd:8000", session, max_retries=1)
        result = await client.classify("fake_b64")

        assert result.fallback is True
        assert session.post.call_count == 2

    @pytest.mark.asyncio
    async def test_server_error_then_success_no_fallback(self):
        session = MagicMock()
        session.post = MagicMock(side_effect=[
            _mock_post_response(503),
            _mock_post_response(200, _success_payload(label=0)),
        ])

        client = AMDHttpClient("http://amd:8000", session, max_retries=1)
        result = await client.classify("fake_b64")

        assert result.fallback is False
        assert result.label == 0
        assert session.post.call_count == 2

    @pytest.mark.asyncio
    async def test_malformed_response_returns_fallback(self):
        session = MagicMock()
        # Return 200 with a broken json (raises on .json()).
        mock_response = AsyncMock()
        mock_response.status = 200
        mock_response.json = AsyncMock(side_effect=ValueError("bad json"))
        mock_response.text = AsyncMock(return_value="not json")
        mock_response.raise_for_status = MagicMock()
        mock_response.__aenter__ = AsyncMock(return_value=mock_response)
        mock_response.__aexit__ = AsyncMock(return_value=False)
        session.post = MagicMock(return_value=mock_response)

        client = AMDHttpClient("http://amd:8000", session, max_retries=0)
        result = await client.classify("fake_b64")

        assert result.fallback is True


# ---------------------------------------------------------------------------
# classify_from_url()
# ---------------------------------------------------------------------------


class TestClassifyFromUrl:
    @pytest.mark.asyncio
    async def test_download_failure_returns_fallback(self):
        session = MagicMock()
        session.get = MagicMock(return_value=_mock_get_response(404))

        client = AMDHttpClient("http://amd:8000", session, max_retries=0)
        result = await client.classify_from_url("[URL_REDACTED]")

        assert result.fallback is True
        assert result.rule_triggered == "AMD_DOWNLOAD_FAILED"

    @pytest.mark.asyncio
    async def test_download_and_classify_success(self, monkeypatch):
        # Audio bytes are irrelevant — the trimming path is monkeypatched
        # to return a known WAV. The classify step is the one we assert on.
        fake_audio = b"RIFF....WAVEfmt ...."
        fake_wav = b"RIFF...TRIMMED_WAV"

        session = MagicMock()
        session.get = MagicMock(return_value=_mock_get_response(200, fake_audio))
        session.post = MagicMock(return_value=_mock_post_response(200, _success_payload(label=2)))

        # Monkeypatch the module-level helper so we do NOT require soundfile
        # in the test environment.
        import adapters.secondary.amd.amd_http_client as mod
        monkeypatch.setattr(
            mod,
            "_trim_and_convert_to_wav",
            lambda audio_bytes, max_seconds, target_sr: (fake_wav, target_sr),
        )

        client = AMDHttpClient("http://amd:8000", session)
        result = await client.classify_from_url("[URL_REDACTED]")

        assert result.label == 2
        assert result.label_name == "Voicemail"

        # Ensure the base64 payload sent matches our trimmed wav.
        _, kwargs = session.post.call_args
        sent_b64 = kwargs["json"]["audio_b64"]
        assert base64.b64decode(sent_b64) == fake_wav

    @pytest.mark.asyncio
    async def test_trim_failure_sends_raw_bytes(self, monkeypatch):
        raw = b"RIFF...OK"

        session = MagicMock()
        session.get = MagicMock(return_value=_mock_get_response(200, raw))
        session.post = MagicMock(return_value=_mock_post_response(200, _success_payload(label=0)))

        import adapters.secondary.amd.amd_http_client as mod

        def _raise_import(*_, **__):
            raise ImportError("soundfile missing")

        monkeypatch.setattr(mod, "_trim_and_convert_to_wav", _raise_import)

        client = AMDHttpClient("http://amd:8000", session)
        result = await client.classify_from_url("[URL_REDACTED]")

        assert result.label == 0
        _, kwargs = session.post.call_args
        assert base64.b64decode(kwargs["json"]["audio_b64"]) == raw

    @pytest.mark.asyncio
    async def test_respects_byte_cap(self, monkeypatch):
        # Produce 10 MB of body, cap at 1 KB.
        big = b"x" * (10 * 1024 * 1024)
        session = MagicMock()
        session.get = MagicMock(return_value=_mock_get_response(200, big))
        session.post = MagicMock(return_value=_mock_post_response(200, _success_payload(label=0)))

        import adapters.secondary.amd.amd_http_client as mod
        captured_size: dict = {}

        def _fake_trim(audio_bytes, max_seconds, target_sr):
            captured_size["size"] = len(audio_bytes)
            return audio_bytes[:100], target_sr

        monkeypatch.setattr(mod, "_trim_and_convert_to_wav", _fake_trim)

        client = AMDHttpClient("http://amd:8000", session, max_audio_bytes=1024)
        await client.classify_from_url("[URL_REDACTED]")

        # Size must be at or very near the cap (cap + one chunk at most).
        assert captured_size["size"] <= 1024 + 64 * 1024


# ---------------------------------------------------------------------------
# health()
# ---------------------------------------------------------------------------


class TestHealth:
    @pytest.mark.asyncio
    async def test_health_success(self):
        session = MagicMock()
        session.get = MagicMock(return_value=_mock_get_response(200))
        client = AMDHttpClient("http://amd:8000", session)
        assert await client.health() is True

    @pytest.mark.asyncio
    async def test_health_failure_returns_false(self):
        session = MagicMock()
        session.get = MagicMock(side_effect=asyncio.TimeoutError())
        client = AMDHttpClient("http://amd:8000", session)
        assert await client.health() is False


# ---------------------------------------------------------------------------
# safe_fallback()
# ---------------------------------------------------------------------------


class TestSafeFallback:
    def test_shape(self):
        r = safe_fallback(reason="TEST", latency_ms=12.3)
        assert r.label == 0
        assert r.label_name == "Human"
        assert r.fallback is True
        assert r.rule_triggered == "TEST"
        assert r.latency_ms == 12.3
        assert r.probabilities[0] == 1.0
