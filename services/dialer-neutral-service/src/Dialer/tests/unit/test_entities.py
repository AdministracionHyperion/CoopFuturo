"""Unit tests for domain entities."""

import pytest
from unittest.mock import MagicMock

from core.domain.entities.call import Call
from core.domain.entities.campaign import Campaign, CampaignStatus
from core.domain.entities.ddi import DDI
from core.domain.entities.agent import Agent
from core.domain.entities.schedule_slot import ScheduleSlot
from core.domain.value_objects.call_status import CallStatus
from core.domain.value_objects.phone_number import PhoneNumber
from core.domain.value_objects.time_window import TimeWindow
from tests.fixtures.safe_test_values import (
    TEST_ONLY_CO_FIXED,
    TEST_ONLY_CO_MOBILE,
    TEST_ONLY_GB_NUMBER,
    TEST_ONLY_US_NATIONAL,
    TEST_ONLY_US_NUMBER,
)


class TestPhoneNumber:
    def test_valid_e164(self):
        pn = PhoneNumber(TEST_ONLY_US_NUMBER)
        assert pn.value == TEST_ONLY_US_NUMBER

    def test_auto_prefix(self):
        pn = PhoneNumber(TEST_ONLY_US_NATIONAL)
        assert pn.value == TEST_ONLY_US_NUMBER

    def test_invalid_number(self):
        with pytest.raises(ValueError):
            PhoneNumber("abc")

    def test_area_code(self):
        pn = PhoneNumber(TEST_ONLY_US_NUMBER)
        assert pn.area_code == TEST_ONLY_US_NUMBER[2:5]

    def test_country_code(self):
        pn = PhoneNumber(TEST_ONLY_US_NUMBER)
        assert pn.country_code == "1"

    def test_non_nanp(self):
        pn = PhoneNumber(TEST_ONLY_GB_NUMBER)
        assert pn.area_code == ""

    def test_equality(self):
        a = PhoneNumber(TEST_ONLY_CO_MOBILE)
        b = PhoneNumber(TEST_ONLY_CO_MOBILE)
        assert a == b

    def test_hashable(self):
        pn = PhoneNumber(TEST_ONLY_CO_MOBILE)
        s = {pn}
        assert pn in s


class TestCallStatus:
    def test_terminal_states(self):
        assert CallStatus.COMPLETED.is_terminal
        assert CallStatus.FAILED.is_terminal
        assert not CallStatus.QUEUED.is_terminal

    def test_valid_transition(self):
        assert CallStatus.QUEUED.can_transition_to(CallStatus.INITIATED)

    def test_invalid_transition(self):
        assert not CallStatus.COMPLETED.can_transition_to(CallStatus.QUEUED)

    def test_initiated_transitions(self):
        assert CallStatus.INITIATED.can_transition_to(CallStatus.ANSWERED)
        assert CallStatus.INITIATED.can_transition_to(CallStatus.FAILED)
        assert CallStatus.INITIATED.can_transition_to(CallStatus.VOICEMAIL)


class TestTimeWindow:
    def test_valid_window(self):
        from datetime import time
        tw = TimeWindow(start=time(8, 0), end=time(21, 0))
        assert tw.duration_hours == 13.0

    def test_contains(self):
        from datetime import time
        tw = TimeWindow(start=time(8, 0), end=time(21, 0))
        assert tw.contains(time(10, 0))
        assert not tw.contains(time(7, 0))
        assert not tw.contains(time(21, 0))

    def test_invalid_window(self):
        from datetime import time
        with pytest.raises(ValueError):
            TimeWindow(start=time(21, 0), end=time(8, 0))


class TestCall:
    def _make_campaign(self):
        return Campaign.create("Test", "agent_123", 100)

    def _make_contact(self):
        m = MagicMock()
        m.id = 1
        m.phone = TEST_ONLY_CO_MOBILE
        return m

    def test_create(self):
        call = Call.create(self._make_contact(), self._make_campaign())
        assert call.status == CallStatus.QUEUED
        assert call.phone_to.value == TEST_ONLY_CO_MOBILE

    def test_initiate(self):
        call = Call.create(self._make_contact(), self._make_campaign())
        ddi = MagicMock(phone_number_id="ddi_1", phone_number=TEST_ONLY_CO_FIXED)
        call.mark_initiated("conv_123", ddi)
        assert call.status == CallStatus.INITIATED
        assert call.conversation_id == "conv_123"

    def test_fail(self):
        call = Call.create(self._make_contact(), self._make_campaign())
        call.mark_failed("timeout")
        assert call.status == CallStatus.FAILED
        assert call.error_msg == "timeout"

    def test_invalid_transition_raises(self):
        call = Call.create(self._make_contact(), self._make_campaign())
        call.mark_failed("err")
        with pytest.raises(ValueError):
            call.mark_answered()

    def test_full_lifecycle(self):
        call = Call.create(self._make_contact(), self._make_campaign())
        ddi = MagicMock(phone_number_id="ddi_1", phone_number=TEST_ONLY_CO_FIXED)
        call.mark_initiated("conv_123", ddi)
        call.mark_answered()
        call.mark_completed(duration_sec=45.0, summary="Good call")
        assert call.status == CallStatus.COMPLETED
        assert call.duration_sec == 45.0

    def test_to_dict(self):
        call = Call.create(self._make_contact(), self._make_campaign())
        d = call.to_dict()
        assert "id" in d
        assert d["status"] == "queued"

    def test_mark_classified_sets_all_fields(self):
        call = Call.create(self._make_contact(), self._make_campaign())
        call.mark_classified(
            label=2,
            label_name="Voicemail",
            confidence=0.87,
            rule_triggered="BEEP_DETECTED",
            was_fallback=False,
            latency_ms=42.0,
        )
        assert call.amd_label == 2
        assert call.amd_label_name == "Voicemail"
        assert call.amd_confidence == pytest.approx(0.87)
        assert call.amd_rule_triggered == "BEEP_DETECTED"
        assert call.amd_was_fallback is False
        assert call.amd_latency_ms == pytest.approx(42.0)
        assert call.amd_classified_at is not None

    def test_mark_classified_does_not_change_call_status(self):
        """AMD classification is metadata only — status transitions are driven
        by the use case, not by ``mark_classified``."""
        call = Call.create(self._make_contact(), self._make_campaign())
        status_before = call.status
        call.mark_classified(label=0, label_name="Human", confidence=1.0)
        assert call.status == status_before

    def test_to_dict_includes_amd_fields(self):
        call = Call.create(self._make_contact(), self._make_campaign())
        call.mark_classified(label=1, label_name="Machine", confidence=0.5)
        d = call.to_dict()
        assert d["amd_label"] == 1
        assert d["amd_label_name"] == "Machine"
        assert d["amd_confidence"] == pytest.approx(0.5)
        assert "amd_classified_at" in d

    def test_default_amd_fields_are_none_before_classification(self):
        call = Call.create(self._make_contact(), self._make_campaign())
        assert call.amd_label is None
        assert call.amd_label_name is None
        assert call.amd_confidence is None
        assert call.amd_was_fallback is False  # boolean default, not None


class TestCampaign:
    def test_create(self):
        c = Campaign.create("Test Campaign", "agent_1", 1000)
        assert c.status == CampaignStatus.DRAFT
        assert c.target_calls == 1000

    def test_start(self):
        c = Campaign.create("Test", "agent_1")
        c.start()
        assert c.status == CampaignStatus.ACTIVE

    def test_pause(self):
        c = Campaign.create("Test", "agent_1")
        c.start()
        c.pause()
        assert c.status == CampaignStatus.PAUSED

    def test_cannot_pause_draft(self):
        c = Campaign.create("Test", "agent_1")
        with pytest.raises(ValueError):
            c.pause()

    def test_resume_after_pause(self):
        c = Campaign.create("Test", "agent_1")
        c.start()
        c.pause()
        c.start()
        assert c.status == CampaignStatus.ACTIVE

    def test_complete(self):
        c = Campaign.create("Test", "agent_1", 100)
        c.start()
        c.complete()
        assert c.status == CampaignStatus.COMPLETED

    def test_contact_rate(self):
        c = Campaign.create("Test", "agent_1", 100)
        c.calls_launched = 100
        c.calls_answered = 20
        assert c.contact_rate == pytest.approx(0.2)

    def test_progress(self):
        c = Campaign.create("Test", "agent_1", 1000)
        c.calls_launched = 500
        assert c.progress == pytest.approx(0.5)


class TestDDI:
    def test_create(self):
        ddi = DDI(phone_number_id="pn_123", phone_number=TEST_ONLY_CO_MOBILE)
        assert ddi.elevenlabs_id == "pn_123"
        assert ddi.status == "active"

    def test_record_usage(self):
        ddi = DDI(phone_number_id="pn_123")
        ddi.record_usage()
        assert ddi.calls_today == 1
        assert ddi.calls_total == 1

    def test_reset_daily(self):
        ddi = DDI(phone_number_id="pn_123")
        ddi.record_usage()
        ddi.record_usage()
        ddi.reset_daily_counter()
        assert ddi.calls_today == 0
        assert ddi.calls_total == 2


class TestAgent:
    def test_from_dict(self):
        data = {
            "agent_id": "ag_123",
            "name": "Sales Bot",
            "metadata": {"created_at_unix_secs": 1700000000},
            "tags": ["sales"],
        }
        agent = Agent.from_dict(data)
        assert agent.agent_id == "ag_123"
        assert agent.name == "Sales Bot"
        assert len(agent.tags) == 1


class TestScheduleSlot:
    def test_create(self):
        slot = ScheduleSlot(hour=10, base_cps=60)
        assert slot.effective_cps == 60

    def test_predicted_override(self):
        slot = ScheduleSlot(hour=10, base_cps=60, predicted_cps=45)
        assert slot.effective_cps == 45

    def test_invalid_hour(self):
        with pytest.raises(ValueError):
            ScheduleSlot(hour=25, base_cps=10)

    def test_contact_rate(self):
        slot = ScheduleSlot(hour=10, base_cps=60, calls_in_slot=100, calls_answered=20)
        assert slot.slot_contact_rate == pytest.approx(0.2)
