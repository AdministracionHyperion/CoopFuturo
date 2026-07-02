#!/usr/bin/env python3
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PublicWebhookSafetyConfig:
    public_enabled: bool = False
    synthetic_staging_enabled: bool = False
    metadata_only: bool = True
    transcript_qa_enabled: bool = False
    audio_capture_enabled: bool = False
    raw_payload_persistence: bool = False
    provider_egress_enabled: bool = False
    live_calls_enabled: bool = False
    provider_connected: bool = False


def _assert_disabled_by_default(config: PublicWebhookSafetyConfig) -> None:
    failures: list[str] = []
    if config.public_enabled:
        failures.append("public webhook must be disabled by default")
    _assert_common_safety(config, failures)

    if failures:
        raise AssertionError("; ".join(failures))


def _assert_public_synthetic_safe(config: PublicWebhookSafetyConfig) -> None:
    failures: list[str] = []
    if not config.public_enabled:
        failures.append("public webhook must be enabled for approved synthetic rehearsal")
    if not config.synthetic_staging_enabled:
        failures.append("synthetic staging mode must be enabled")
    _assert_common_safety(config, failures)

    if failures:
        raise AssertionError("; ".join(failures))


def _assert_common_safety(
    config: PublicWebhookSafetyConfig,
    failures: list[str],
) -> None:
    if not config.metadata_only:
        failures.append("metadata-only mode must be enabled")
    if config.transcript_qa_enabled:
        failures.append("transcript QA must remain disabled")
    if config.audio_capture_enabled:
        failures.append("audio capture must remain disabled")
    if config.raw_payload_persistence:
        failures.append("raw payload persistence must remain disabled")
    if config.provider_egress_enabled:
        failures.append("provider egress must remain disabled")
    if config.live_calls_enabled:
        failures.append("live calls must remain disabled")
    if config.provider_connected:
        failures.append("real provider webhook must remain disconnected")


def main() -> int:
    _assert_disabled_by_default(PublicWebhookSafetyConfig())
    _assert_public_synthetic_safe(
        PublicWebhookSafetyConfig(
            public_enabled=True,
            synthetic_staging_enabled=True,
        )
    )
    print("PUBLIC_WEBHOOK_SAFETY_REHEARSAL_PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

