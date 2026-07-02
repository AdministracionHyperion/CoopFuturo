"""Port for publishing per-call outcome back to the DDI rotator.

The Dialer picks a DDI via ``INumberRotation.get_optimal_number``; once
the call finishes we owe the rotator a tiny payload so its learning
loop can converge (Thompson counters, EMA, etc.).

Two things matter in the design:

    * It is a **fire-and-forget** side channel. The webhook handler
      must not fail if the rotator is unreachable -- the DB write and
      the AMD classification are the authoritative steps.

    * The payload is intentionally tiny: phone + agent + outcome +
      optional AMD label + duration. The rotator derives everything
      else (success / alpha / beta / EMA) itself.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Literal, Optional


# The same vocabulary the ASR accepts. Keeping it here (not a separate
# enum) means the compiler catches typos at the call sites in the use
# case with no runtime cost.
Outcome = Literal["answered", "voicemail", "no_answer", "failed", "spam"]
AMDLabel = Literal["human", "machine", "voicemail", "ivr", "silence"]


class IFeedbackPublisher(ABC):
    """Outbound port: notify the rotator about a finished call."""

    @abstractmethod
    async def publish(
        self,
        *,
        phone_number: str,
        agent_id: str,
        outcome: Outcome,
        destination: Optional[str] = None,
        amd_label: Optional[AMDLabel] = None,
        duration_sec: Optional[int] = None,
    ) -> None:
        """Send the outcome. MUST NEVER raise on upstream errors --
        implementations swallow them and log instead."""
