"""Regression tests for ``ElevenLabsCallProvider.initiate_call`` retry
semantics.

The POST ``/convai/sip-trunk/outbound-call`` is NOT idempotent: once
EL accepts the request it immediately places a call through the SIP
trunk. If the client retries after a timeout, EL receives the same
dispatch a second time and the callee gets two phones ringing. We
reproduced this in the field and these tests pin the fix in place.

We assert that:

  * asyncio.TimeoutError ............ bubbles up AFTER a single attempt
                                      (never retried -- not idempotent).
  * aiohttp.ClientConnectionError ... retried. These are honest network
                                      failures where the request almost
                                      certainly did NOT reach EL.
  * ElevenLabsRateLimitError (429) .. retried, so transient 429s don't
                                      break a batch.
  * Happy path ...................... exactly one HTTP call, returns the
                                      parsed CallResult.
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock

import aiohttp
import pytest

from adapters.secondary.elevenlabs.elevenlabs_call_provider import (
    ElevenLabsCallProvider,
    ElevenLabsRateLimitError,
)


# ---------------------------------------------------------------------------
#  Test helpers
# ---------------------------------------------------------------------------


def _mock_session(
    *,
    response_status: int = 200,
    response_json: dict | None = None,
    raise_on_post: Exception | None = None,
    raise_n_times: int = 0,
):
    """Build a fake aiohttp.ClientSession whose ``.post`` either raises
    ``raise_on_post`` the first ``raise_n_times`` invocations and then
    succeeds, or always succeeds with the given status/body.

    We keep a plain call counter on the session so tests can assert
    "how many HTTP attempts actually fired".
    """
    session = MagicMock(spec=aiohttp.ClientSession)
    session.call_count = 0

    def _make_success_ctx():
        resp = MagicMock()
        resp.status = response_status
        resp.json = AsyncMock(return_value=response_json or {
            "success": True,
            "conversation_id": "conv_test",
            "sip_call_id": "sip_test",
        })
        resp.raise_for_status = MagicMock()

        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=resp)
        ctx.__aexit__ = AsyncMock(return_value=None)
        return ctx

    def _post(*_args, **_kwargs):
        session.call_count += 1
        if raise_on_post is not None and session.call_count <= raise_n_times:
            # aiohttp surfaces a TimeoutError here when the body never
            # arrives within the configured ClientTimeout; we raise
            # directly from .post to mimic that path.
            raise raise_on_post
        return _make_success_ctx()

    session.post = MagicMock(side_effect=_post)
    return session


async def _call(provider: ElevenLabsCallProvider):
    return await provider.initiate_call(
        agent_id="agent_x",
        phone_number_id="phnum_x",
        to_number="[PHONE_REDACTED]",
    )


# ---------------------------------------------------------------------------
#  Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_happy_path_single_http_call():
    session = _mock_session()
    provider = ElevenLabsCallProvider("k", session)

    result = await _call(provider)

    assert session.call_count == 1
    assert result.conversation_id == "conv_test"
    assert result.sip_call_id == "sip_test"


@pytest.mark.asyncio
async def test_timeout_is_NOT_retried():
    """The critical regression: a TimeoutError must never cause a second
    POST. Two ringing phones at the callee is a real-world incident
    this test exists to prevent from recurring."""
    session = _mock_session(
        raise_on_post=asyncio.TimeoutError("simulated slow EL response"),
        raise_n_times=99,  # would loop forever if retries were on
    )
    provider = ElevenLabsCallProvider("k", session)

    with pytest.raises(asyncio.TimeoutError):
        await _call(provider)

    assert session.call_count == 1, (
        f"TimeoutError must not trigger a retry (got {session.call_count} "
        f"POSTs). The endpoint is non-idempotent: a retry = ghost call."
    )


@pytest.mark.asyncio
async def test_connection_error_IS_retried():
    """Honest network failures (DNS, TCP reset before the request body
    lands) are retried: the dispatch almost certainly didn't reach EL.
    We make the first 2 attempts fail, the 3rd succeed."""
    session = _mock_session(
        raise_on_post=aiohttp.ClientConnectionError("simulated TCP reset"),
        raise_n_times=2,
    )
    provider = ElevenLabsCallProvider("k", session)

    result = await _call(provider)

    assert session.call_count == 3
    assert result.conversation_id == "conv_test"


@pytest.mark.asyncio
async def test_rate_limit_is_retried():
    """When EL responds 429 the backoff layer re-throws the raw
    ElevenLabsRateLimitError, which is listed in the retry predicate.
    After a transient 429 the next attempt succeeds."""
    # Tricky: the 429 path exits the ``async with`` cleanly (status is
    # checked AFTER __aenter__), so we simulate it by having .post raise
    # the domain error directly for the first attempts.
    session = _mock_session(
        raise_on_post=ElevenLabsRateLimitError("429"),
        raise_n_times=1,
    )
    provider = ElevenLabsCallProvider("k", session)

    result = await _call(provider)

    assert session.call_count == 2
    assert result.conversation_id == "conv_test"
