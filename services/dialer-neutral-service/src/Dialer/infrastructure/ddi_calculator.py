"""Calculate required DDIs for a daily call target.

Formula:
  Weighted avg duration per attempt: 0.2 * 90s + 0.8 * 30s = 42s
  DDI capacity/day = operating_hours * 3600
  DDIs needed = (target * avg_duration) / capacity * safety_factor
"""

from __future__ import annotations


def calculate_required_ddis(
    daily_target: int,
    operating_hours: int = 8,
    avg_attempt_duration_sec: int = 42,
    safety_factor: float = 2.0,
) -> dict:
    total_seconds_needed = daily_target * avg_attempt_duration_sec
    ddi_capacity_per_day = operating_hours * 3600
    min_ddis = total_seconds_needed / ddi_capacity_per_day
    recommended = int(min_ddis * safety_factor)

    return {
        "daily_target": daily_target,
        "min_ddis": int(min_ddis),
        "recommended_ddis": recommended,
        "operating_hours": operating_hours,
        "message": (
            f"Para {daily_target:,} llamadas/dia necesitas "
            f"minimo {int(min_ddis):,} DDIs, "
            f"recomendado {recommended:,} (factor seguridad {safety_factor}x)"
        ),
    }
