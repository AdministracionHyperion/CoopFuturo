"""Synthetic replay guard for post-call webhook rehearsals."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class WebhookReplayResult:
    accepted: bool
    reason: str


class InMemoryWebhookReplayGuard:
    """Process-local replay guard used only for synthetic rehearsals and tests."""

    def __init__(self) -> None:
        self._seen_event_ids: set[str] = set()

    def claim_event(self, event_id: str | None) -> WebhookReplayResult:
        safe_event_id = (event_id or "").strip()
        if not safe_event_id:
            return WebhookReplayResult(False, "missing_event_id")
        if safe_event_id in self._seen_event_ids:
            return WebhookReplayResult(False, "replayed_event_id")
        self._seen_event_ids.add(safe_event_id)
        return WebhookReplayResult(True, "event_id_accepted")

    def reset(self) -> None:
        self._seen_event_ids.clear()
