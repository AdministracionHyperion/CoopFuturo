"""Integration tests for the campaigns REST API.

Covers the three endpoints added in "Level 2" of the WebApp wiring:

    * POST /api/campaigns/{id}/contacts  — upload CSV/XLSX
    * POST /api/campaigns/{id}/start     — build and run a CallDispatcher
    * POST /api/campaigns/{id}/stop      — gracefully shut it down

All tests run against a self-contained FastAPI app with in-memory fakes for
the campaign repository and the dispatcher factory; no DB / ElevenLabs
connection is touched.
"""

from __future__ import annotations

import asyncio
from typing import Any, AsyncIterator

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from adapters.primary.api.routes.campaigns import (
    _active_dispatchers,
    router as campaigns_router,
    set_dependencies as set_campaign_deps,
)
from core.domain.entities.campaign import Campaign, CampaignStatus
from tests.fixtures.safe_test_values import (
    TEST_ONLY_CO_FIXED,
    TEST_ONLY_CO_MOBILE,
    TEST_ONLY_US_NUMBER,
)


# ---------------------------------------------------------------------------
#  Fakes
# ---------------------------------------------------------------------------


class _FakeCampaignRepo:
    """In-memory repo with just enough API surface for the router."""

    def __init__(self) -> None:
        self._campaigns: dict[str, Campaign] = {}
        self._contacts: dict[str, list[Any]] = {}

    async def save(self, campaign: Campaign) -> None:
        self._campaigns[campaign.id] = campaign

    async def get(self, campaign_id: str) -> Campaign | None:
        return self._campaigns.get(campaign_id)

    async def list_all(self) -> list[Campaign]:
        return list(self._campaigns.values())

    async def bulk_insert_contacts(
        self, contacts: list[Any], campaign_id: str
    ) -> int:
        self._contacts.setdefault(campaign_id, []).extend(contacts)
        return len(contacts)

    async def count_pending_contacts(self, campaign_id: str) -> int:
        return sum(
            1
            for c in self._contacts.get(campaign_id, [])
            if getattr(c, "status", "pending") == "pending"
        )

    async def stream_contacts(
        self,
        campaign_id: str,
        *,
        batch_size: int = 100,
        only_pending: bool = True,
    ) -> AsyncIterator[Any]:
        for c in list(self._contacts.get(campaign_id, [])):
            if only_pending and getattr(c, "status", "pending") != "pending":
                continue
            yield c


class _FakeDispatcher:
    """Records ``stats`` and exposes ``stop()`` / ``pause()`` like the real one.

    ``run`` blocks on an internal event that ``stop()`` sets, so we can
    deterministically assert that ``/stop`` brings it down and the task
    resolves within the test timeout.
    """

    def __init__(self) -> None:
        self._stop_event = asyncio.Event()
        self.paused = False
        self.ran = False

        class _Stats:
            launched = 3
            answered = 1
            failed = 0
            contact_rate = 0.33
            current_cps = 2
            active_workers = 1

        self.stats = _Stats()

    async def run(self, _campaign: Any, _contacts: Any) -> None:
        self.ran = True
        # Consume the iterator so the repo's cursor is exercised, but don't
        # block on network I/O. Then wait until someone calls ``stop()``.
        try:
            async for _ in _contacts:
                pass
        except TypeError:
            pass
        await self._stop_event.wait()

    def stop(self) -> None:
        self._stop_event.set()

    def pause(self) -> None:
        self.paused = True


class _FakeContainer:
    """Minimal container that ``build_dispatcher`` can return a fake from."""

    def __init__(self, buildable: bool = True) -> None:
        self._buildable = buildable
        self.built: list[_FakeDispatcher] = []

    def can_build_dispatcher(self) -> tuple[bool, list[str]]:
        return (self._buildable, [] if self._buildable else ["call_provider"])

    def build_dispatcher(self, *, cps: int | None = None) -> _FakeDispatcher:
        if not self._buildable:
            raise RuntimeError("Cannot build dispatcher -- missing deps")
        d = _FakeDispatcher()
        self.built.append(d)
        return d


# ---------------------------------------------------------------------------
#  Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def fake_repo() -> _FakeCampaignRepo:
    return _FakeCampaignRepo()


@pytest.fixture
def fake_container() -> _FakeContainer:
    return _FakeContainer(buildable=True)


@pytest.fixture
def app(
    fake_repo: _FakeCampaignRepo, fake_container: _FakeContainer
) -> FastAPI:
    app = FastAPI()
    app.include_router(campaigns_router)
    set_campaign_deps(fake_repo, fake_container)
    yield app
    # Reset module-level state so tests do not bleed into each other.
    set_campaign_deps(None, None)
    _active_dispatchers.clear()


@pytest.fixture
def client(app: FastAPI) -> TestClient:
    return TestClient(app)


def _sync(coro: Any) -> Any:
    """Run ``coro`` on a fresh event loop and return its result.

    Python 3.14 deprecated ``asyncio.get_event_loop()`` outside a running
    loop, so the classic ``loop.run_until_complete`` pattern no longer
    works from a plain sync test. ``asyncio.run`` is fine to use between
    ``TestClient`` calls because each client call manages its own loop
    internally and releases it before returning.
    """
    return asyncio.run(coro)


# ---------------------------------------------------------------------------
#  Upload contacts
# ---------------------------------------------------------------------------


_CSV_BODY = (
    "phone,first_name,last_name\n"
    f"{TEST_ONLY_CO_MOBILE},Juan,Perez\n"
    f"{TEST_ONLY_CO_FIXED},Maria,Gomez\n"
    f"{TEST_ONLY_US_NUMBER},Carlos,Rodriguez\n"
).encode("utf-8")


class TestUploadContacts:
    def test_upload_csv_inserts_contacts(
        self, client: TestClient, fake_repo: _FakeCampaignRepo
    ) -> None:
        # Manual seed avoids a fixture-ordering headache with async.
        c = Campaign.create(name="upload-test", agent_id="agent_xyz")
        _sync(fake_repo.save(c))

        response = client.post(
            f"/api/campaigns/{c.id}/contacts",
            files={"file": ("leads.csv", _CSV_BODY, "text/csv")},
        )
        assert response.status_code == 201, response.text
        body = response.json()
        assert body["campaign_id"] == c.id
        assert body["file_name"] == "leads.csv"
        assert body["contacts_loaded"] == 3
        assert body["contacts_invalid"] == 0
        assert body["total_contacts_in_campaign"] == 3

    def test_upload_skips_invalid_rows(
        self, client: TestClient, fake_repo: _FakeCampaignRepo
    ) -> None:
        c = Campaign.create(name="upload-test", agent_id="agent_xyz")
        _sync(fake_repo.save(c))

        body = (
            "phone,first_name\n"
            f"{TEST_ONLY_CO_MOBILE},Juan\n"
            "not-a-phone,Fulano\n"     # invalid
            ",Sin-Numero\n"            # invalid (empty phone)
            f"{TEST_ONLY_US_NUMBER},Carlos\n"
        ).encode("utf-8")
        response = client.post(
            f"/api/campaigns/{c.id}/contacts",
            files={"file": ("mixed.csv", body, "text/csv")},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["contacts_loaded"] == 2
        assert data["contacts_invalid"] == 2
        assert data["rows_read"] == 4

    def test_upload_ignores_trailing_blank_lines(
        self, client: TestClient, fake_repo: _FakeCampaignRepo
    ) -> None:
        """A CSV ending in one or more blank lines (PowerShell's
        ``Set-Content`` and many editors produce this) must not report
        ghost ``contacts_invalid`` rows. Before the fix, a single-contact
        CSV with a trailing newline reported ``rows_read=2, invalid=1``
        and scared the operator into thinking a row was malformed."""
        c = Campaign.create(name="upload-test", agent_id="agent_xyz")
        _sync(fake_repo.save(c))

        body = (
            "phone,first_name,last_name\n"
            f"{TEST_ONLY_CO_MOBILE},Juan Pablo,Test\n"
            "\n"          # trailing blank line
            "   \n"       # whitespace-only line
        ).encode("utf-8")
        response = client.post(
            f"/api/campaigns/{c.id}/contacts",
            files={"file": ("leads.csv", body, "text/csv")},
        )
        assert response.status_code == 201, response.text
        data = response.json()
        assert data["contacts_loaded"] == 1
        assert data["contacts_invalid"] == 0, (
            "trailing blank lines should not be counted as malformed rows"
        )
        assert data["rows_read"] == 1

    def test_upload_rejects_unknown_extension(
        self, client: TestClient, fake_repo: _FakeCampaignRepo
    ) -> None:
        c = Campaign.create(name="upload-test", agent_id="agent_xyz")
        _sync(fake_repo.save(c))

        response = client.post(
            f"/api/campaigns/{c.id}/contacts",
            files={"file": ("leads.txt", b"phone\n+[PHONE_REDACTED]\n", "text/plain")},
        )
        assert response.status_code == 400
        assert "extension" in response.json()["detail"].lower()

    def test_upload_empty_file_is_rejected(
        self, client: TestClient, fake_repo: _FakeCampaignRepo
    ) -> None:
        c = Campaign.create(name="upload-test", agent_id="agent_xyz")
        _sync(fake_repo.save(c))

        response = client.post(
            f"/api/campaigns/{c.id}/contacts",
            files={"file": ("empty.csv", b"", "text/csv")},
        )
        assert response.status_code == 400
        assert "empty" in response.json()["detail"].lower()

    def test_upload_404_when_campaign_missing(
        self, client: TestClient
    ) -> None:
        response = client.post(
            "/api/campaigns/does-not-exist/contacts",
            files={"file": ("leads.csv", _CSV_BODY, "text/csv")},
        )
        assert response.status_code == 404


# ---------------------------------------------------------------------------
#  Start / Stop dispatcher
# ---------------------------------------------------------------------------


class TestStartStop:
    def test_start_without_contacts_409(
        self, client: TestClient, fake_repo: _FakeCampaignRepo
    ) -> None:
        c = Campaign.create(name="nostart", agent_id="agent_xyz")
        _sync(fake_repo.save(c))

        response = client.post(f"/api/campaigns/{c.id}/start")
        assert response.status_code == 409
        assert "no pending contacts" in response.json()["detail"].lower()

    def test_start_requires_container(
        self,
        fake_repo: _FakeCampaignRepo,
    ) -> None:
        # Build an app wired WITHOUT a container; expect 503.
        app = FastAPI()
        app.include_router(campaigns_router)
        set_campaign_deps(fake_repo, None)
        try:
            client = TestClient(app)
            c = Campaign.create(name="noctr", agent_id="agent_xyz")
            _sync(fake_repo.save(c))
            # Seed a contact so we'd get past the pending-check.
            _sync(
                fake_repo.bulk_insert_contacts(
                    [_mk_contact(TEST_ONLY_CO_MOBILE)], c.id
                )
            )
            response = client.post(f"/api/campaigns/{c.id}/start")
            assert response.status_code == 503
        finally:
            set_campaign_deps(None, None)
            _active_dispatchers.clear()

    @pytest.mark.asyncio
    async def test_start_launches_dispatcher(
        self,
        app: FastAPI,
        fake_repo: _FakeCampaignRepo,
        fake_container: _FakeContainer,
    ) -> None:
        # The fake dispatcher's ``run()`` only returns once ``stop()`` is
        # called, so we need a persistent event loop across requests. The
        # sync TestClient closes its loop after every call and would cancel
        # the task, so we use httpx.AsyncClient with ASGITransport instead.
        c = Campaign.create(name="run-me", agent_id="agent_xyz")
        await fake_repo.save(c)
        await fake_repo.bulk_insert_contacts(
            [_mk_contact(TEST_ONLY_CO_MOBILE), _mk_contact(TEST_ONLY_US_NUMBER)],
            c.id,
        )

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://testserver"
        ) as ac:
            response = await ac.post(f"/api/campaigns/{c.id}/start")
            assert response.status_code == 200, response.text
            body = response.json()
            assert body["status"] == "active"

            # A dispatcher was built and is tracked in the live map.
            assert len(fake_container.built) == 1
            assert c.id in _active_dispatchers

            # Second /start is rejected (idempotency).
            response2 = await ac.post(f"/api/campaigns/{c.id}/start")
            assert response2.status_code == 409

            # Clean up so the next test starts from an empty _active_dispatchers.
            await ac.post(f"/api/campaigns/{c.id}/stop")

    def test_stop_without_active_dispatcher_is_noop(
        self, client: TestClient, fake_repo: _FakeCampaignRepo
    ) -> None:
        c = Campaign.create(name="nostop", agent_id="agent_xyz")
        _sync(fake_repo.save(c))

        response = client.post(f"/api/campaigns/{c.id}/stop")
        assert response.status_code == 200
        assert response.json()["status"] == "draft"

    @pytest.mark.asyncio
    async def test_stop_brings_dispatcher_down(
        self,
        app: FastAPI,
        fake_repo: _FakeCampaignRepo,
        fake_container: _FakeContainer,
    ) -> None:
        c = Campaign.create(name="run-and-stop", agent_id="agent_xyz")
        await fake_repo.save(c)
        await fake_repo.bulk_insert_contacts(
            [_mk_contact(TEST_ONLY_CO_MOBILE)], c.id
        )

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://testserver"
        ) as ac:
            started = await ac.post(f"/api/campaigns/{c.id}/start")
            assert started.status_code == 200
            dispatcher = fake_container.built[0]

            stopped = await ac.post(f"/api/campaigns/{c.id}/stop")
            assert stopped.status_code == 200
            # After stop: campaign transitions to paused (it was active) and
            # the dispatcher is removed from the live map.
            assert stopped.json()["status"] == "paused"
            assert c.id not in _active_dispatchers
            # And the fake dispatcher saw its stop event set.
            assert dispatcher._stop_event.is_set()


# ---------------------------------------------------------------------------
#  Stats aggregation
# ---------------------------------------------------------------------------


class TestStats:
    def test_stats_zero_when_idle(self, client: TestClient) -> None:
        response = client.get("/api/campaigns/stats")
        assert response.status_code == 200
        body = response.json()
        assert body["launched"] == 0
        assert body["current_cps"] == 0
        assert body["contact_rate"] == 0.0

    @pytest.mark.asyncio
    async def test_stats_aggregates_multiple_dispatchers(
        self,
        app: FastAPI,
        fake_repo: _FakeCampaignRepo,
    ) -> None:
        c1 = Campaign.create(name="c1", agent_id="agent_xyz")
        c2 = Campaign.create(name="c2", agent_id="agent_xyz")
        await fake_repo.save(c1)
        await fake_repo.save(c2)
        await fake_repo.bulk_insert_contacts(
            [_mk_contact(TEST_ONLY_CO_MOBILE)], c1.id
        )
        await fake_repo.bulk_insert_contacts(
            [_mk_contact(TEST_ONLY_US_NUMBER)], c2.id
        )

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://testserver"
        ) as ac:
            await ac.post(f"/api/campaigns/{c1.id}/start")
            await ac.post(f"/api/campaigns/{c2.id}/start")

            body = (await ac.get("/api/campaigns/stats")).json()
            # Each fake dispatcher reports launched=3, answered=1 -> totals 6/2.
            assert body["launched"] == 6
            assert body["answered"] == 2
            assert body["failed"] == 0
            assert body["current_cps"] == 4
            assert body["active_workers"] == 2
            # contact_rate = 2/6 = 0.3333...
            assert abs(body["contact_rate"] - 0.3333) < 0.01

            # Clean up both dispatchers.
            await ac.post(f"/api/campaigns/{c1.id}/stop")
            await ac.post(f"/api/campaigns/{c2.id}/stop")


# ---------------------------------------------------------------------------
#  Helpers
# ---------------------------------------------------------------------------


def _mk_contact(phone_e164: str, **kwargs: Any) -> Any:
    """Return a minimal Contact-shaped object for the fake repo."""
    from core.use_cases.import_contact_list import Contact

    return Contact(
        id=kwargs.get("id", 1),
        phone=phone_e164,
        phone_e164=phone_e164,
        first_name=kwargs.get("first_name", ""),
        last_name=kwargs.get("last_name", ""),
        status=kwargs.get("status", "pending"),
    )
