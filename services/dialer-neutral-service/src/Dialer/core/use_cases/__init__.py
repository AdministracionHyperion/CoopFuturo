"""Use-case exports with lazy imports.

Importing one use case should not require optional dependencies used by an
unrelated use case, such as CSV phone parsing or ML packages.
"""

from __future__ import annotations

from typing import Any

__all__ = [
    "Contact",
    "ImportContactListUseCase",
    "LaunchCampaignUseCase",
    "OptimizeScheduleUseCase",
    "RecordCallOutcomeUseCase",
    "RotateDDIUseCase",
    "ScheduleCallsUseCase",
]


def __getattr__(name: str) -> Any:
    if name in {"Contact", "ImportContactListUseCase"}:
        from .import_contact_list import Contact, ImportContactListUseCase

        return {"Contact": Contact, "ImportContactListUseCase": ImportContactListUseCase}[name]
    if name == "LaunchCampaignUseCase":
        from .launch_campaign import LaunchCampaignUseCase

        return LaunchCampaignUseCase
    if name == "OptimizeScheduleUseCase":
        from .optimize_schedule import OptimizeScheduleUseCase

        return OptimizeScheduleUseCase
    if name == "RecordCallOutcomeUseCase":
        from .record_call_outcome import RecordCallOutcomeUseCase

        return RecordCallOutcomeUseCase
    if name == "RotateDDIUseCase":
        from .rotate_ddi import RotateDDIUseCase

        return RotateDDIUseCase
    if name == "ScheduleCallsUseCase":
        from .schedule_calls import ScheduleCallsUseCase

        return ScheduleCallsUseCase
    raise AttributeError(name)
