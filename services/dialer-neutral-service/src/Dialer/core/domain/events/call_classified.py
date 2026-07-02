"""Domain event: a call's audio has been classified by the AMD service.

Emitted after the post-call webhook has been processed through the AMD pipeline.
Subscribers (RetryManager, MLFeatureRecorder, analytics) can use the label to:
    - Decide smarter retry windows (don't retry voicemail in 5 minutes)
    - Feed the ML scheduler with better contact-rate ground truth
    - Populate analytics dashboards
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional


@dataclass(frozen=True)
class CallClassified:
    call_id: str
    campaign_id: str
    conversation_id: str
    amd_label: int
    amd_label_name: str
    confidence: float
    rule_triggered: str = ""
    was_fallback: bool = False
    latency_ms: Optional[float] = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
