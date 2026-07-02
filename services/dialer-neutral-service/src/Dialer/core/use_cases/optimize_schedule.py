"""Use case: optimize the schedule using ML predictions."""

from __future__ import annotations

from core.ports.inbound.i_scheduler_service import ISchedulerService


class OptimizeScheduleUseCase:
    def __init__(self, scheduler: ISchedulerService):
        self._scheduler = scheduler

    async def execute(self) -> None:
        await self._scheduler.retrain()

    def get_recommended_cps(self) -> int:
        return self._scheduler.get_current_cps()
