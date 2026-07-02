"""Use case: launch a dialing campaign."""

from __future__ import annotations

from typing import AsyncIterator

from core.domain.entities.campaign import Campaign


class LaunchCampaignUseCase:
    def __init__(self, campaign_repo, call_dispatcher):
        self._campaign_repo = campaign_repo
        self._dispatcher = call_dispatcher

    async def execute(
        self, campaign: Campaign, contacts: AsyncIterator
    ) -> None:
        campaign.start()
        await self._campaign_repo.save(campaign)
        await self._dispatcher.run(campaign, contacts)
