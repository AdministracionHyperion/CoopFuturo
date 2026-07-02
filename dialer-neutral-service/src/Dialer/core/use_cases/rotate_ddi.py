"""Use case: get optimal DDI for a call via ASR rotation."""

from __future__ import annotations

from core.ports.outbound.i_number_rotation import ASRSelectionResult, INumberRotation


class RotateDDIUseCase:
    def __init__(self, number_rotation: INumberRotation):
        self._rotation = number_rotation

    async def execute(
        self, agent_id: str, destination: str, region: str | None = None
    ) -> ASRSelectionResult:
        return await self._rotation.get_optimal_number(
            agent_id=agent_id,
            destination=destination,
            region=region,
        )
