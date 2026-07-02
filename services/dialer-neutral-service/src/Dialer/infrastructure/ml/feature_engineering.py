"""Feature engineering for the ML scheduler model."""

from __future__ import annotations

from datetime import datetime
from typing import Any


def build_features_from_slot(
    hour: int,
    weekday: int,
    month: int,
    recent_contact_rate: float = 0.2,
    avg_duration: float = 45.0,
    voicemail_rate: float = 0.3,
    no_answer_rate: float = 0.4,
) -> list[float]:
    return [
        float(hour),
        float(weekday),
        float(month),
        recent_contact_rate,
        avg_duration,
        voicemail_rate,
        no_answer_rate,
    ]


def extract_features_from_calls(calls: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Aggregate raw call data into hourly feature slots."""
    from collections import defaultdict

    slots: dict[int, dict] = defaultdict(lambda: {
        "total": 0, "answered": 0, "voicemail": 0,
        "no_answer": 0, "total_duration": 0.0,
    })

    for c in calls:
        hour = c.get("hour", 0)
        slots[hour]["total"] += 1
        if c.get("status") == "answered":
            slots[hour]["answered"] += 1
        elif c.get("status") == "voicemail":
            slots[hour]["voicemail"] += 1
        elif c.get("status") == "no_answer":
            slots[hour]["no_answer"] += 1
        slots[hour]["total_duration"] += c.get("duration_sec", 0) or 0

    features = []
    for hour, data in sorted(slots.items()):
        total = max(data["total"], 1)
        features.append({
            "hour": hour,
            "weekday": datetime.now().weekday(),
            "month": datetime.now().month,
            "contact_rate": data["answered"] / total,
            "avg_duration": data["total_duration"] / total,
            "voicemail_rate": data["voicemail"] / total,
            "no_answer_rate": data["no_answer"] / total,
        })
    return features
