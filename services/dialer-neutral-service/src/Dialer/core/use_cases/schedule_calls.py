"""Use case: schedule calls according to ML-optimized time slots."""

from __future__ import annotations

from core.domain.entities.schedule_slot import ScheduleSlot

from infrastructure.ml.scheduler_model import COLOMBIA_CPS_SCHEDULE


class ScheduleCallsUseCase:
    def __init__(self, scheduler_service, campaign_repo):
        self._scheduler = scheduler_service
        self._campaign_repo = campaign_repo

    def get_slot(self, hour: int, weekday: int = 2) -> ScheduleSlot:
        base_cps = COLOMBIA_CPS_SCHEDULE.get((hour, weekday), 20)
        predicted = self._scheduler.get_current_cps()
        return ScheduleSlot(
            hour=hour,
            base_cps=base_cps,
            predicted_cps=predicted,
        )

    def get_all_slots(self) -> list[ScheduleSlot]:
        return [self.get_slot(h) for h in range(8, 21)]
