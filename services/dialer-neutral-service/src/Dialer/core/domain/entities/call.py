"""Call entity — state machine for a single outbound call."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

from core.domain.value_objects.call_status import CallStatus
from core.domain.value_objects.phone_number import PhoneNumber


@dataclass
class Call:
    id: str
    campaign_id: str
    contact_id: int
    phone_to: PhoneNumber
    status: CallStatus
    agent_id: str
    ddi_number_id: Optional[str] = None
    ddi_number: Optional[str] = None
    conversation_id: Optional[str] = None
    sip_call_id: Optional[str] = None
    duration_sec: Optional[float] = None
    initiated_at: Optional[datetime] = None
    answered_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    audio_gcs_url: Optional[str] = None
    transcript_gcs_url: Optional[str] = None
    transcript_summary: Optional[str] = None
    outcome_data: dict[str, Any] = field(default_factory=dict)
    error_msg: Optional[str] = None
    compliance_check: dict[str, Any] = field(default_factory=dict)
    dynamic_vars: dict[str, Any] = field(default_factory=dict)
    # AMD (Answering Machine Detection) classification
    amd_label: Optional[int] = None
    amd_label_name: Optional[str] = None
    amd_confidence: Optional[float] = None
    amd_rule_triggered: Optional[str] = None
    amd_was_fallback: bool = False
    amd_latency_ms: Optional[float] = None
    amd_classified_at: Optional[datetime] = None

    @classmethod
    def create(cls, contact: Any, campaign: Any) -> Call:
        return cls(
            id=str(uuid.uuid4()),
            campaign_id=str(campaign.id),
            contact_id=contact.id if hasattr(contact, "id") else 0,
            phone_to=PhoneNumber(contact.phone if hasattr(contact, "phone") else str(contact)),
            status=CallStatus.QUEUED,
            agent_id=str(campaign.agent_id),
            initiated_at=datetime.now(timezone.utc),
        )

    def _transition(self, new_status: CallStatus) -> None:
        if not self.status.can_transition_to(new_status):
            raise ValueError(
                f"Cannot transition from {self.status.value} to {new_status.value}"
            )
        self.status = new_status

    def mark_initiated(self, conversation_id: str, ddi: Any) -> None:
        self._transition(CallStatus.INITIATED)
        self.conversation_id = conversation_id
        self.ddi_number_id = getattr(ddi, "elevenlabs_id", None) or getattr(ddi, "phone_number_id", None)
        self.ddi_number = getattr(ddi, "phone_number", None)
        self.initiated_at = datetime.now(timezone.utc)

    def mark_answered(self) -> None:
        self._transition(CallStatus.ANSWERED)
        self.answered_at = datetime.now(timezone.utc)

    def mark_completed(
        self,
        duration_sec: float = 0,
        audio_url: Optional[str] = None,
        transcript_url: Optional[str] = None,
        summary: Optional[str] = None,
        outcome_data: Optional[dict] = None,
    ) -> None:
        self._transition(CallStatus.COMPLETED)
        self.completed_at = datetime.now(timezone.utc)
        self.duration_sec = duration_sec
        self.audio_gcs_url = audio_url
        self.transcript_gcs_url = transcript_url
        self.transcript_summary = summary
        if outcome_data:
            self.outcome_data = outcome_data

    def mark_failed(self, error_msg: str) -> None:
        self._transition(CallStatus.FAILED)
        self.error_msg = error_msg
        self.completed_at = datetime.now(timezone.utc)

    def mark_voicemail(self) -> None:
        self._transition(CallStatus.VOICEMAIL)
        self.completed_at = datetime.now(timezone.utc)

    def mark_no_answer(self) -> None:
        self._transition(CallStatus.NO_ANSWER)
        self.completed_at = datetime.now(timezone.utc)

    def mark_compliance_skip(self, reason: str = "TCPA") -> None:
        self._transition(CallStatus.COMPLIANCE_SKIP)
        self.compliance_check = {"skipped": True, "reason": reason}
        self.completed_at = datetime.now(timezone.utc)

    def mark_dnc_skip(self) -> None:
        self._transition(CallStatus.DNC_SKIP)
        self.completed_at = datetime.now(timezone.utc)

    def mark_classified(
        self,
        label: int,
        label_name: str,
        confidence: float,
        rule_triggered: str = "",
        was_fallback: bool = False,
        latency_ms: Optional[float] = None,
    ) -> None:
        """Record the AMD classification of the call audio.

        This does NOT change the call's status (``CallStatus``): the status
        transition is driven by the use case using the AMD label as input.
        """
        self.amd_label = label
        self.amd_label_name = label_name
        self.amd_confidence = confidence
        self.amd_rule_triggered = rule_triggered
        self.amd_was_fallback = was_fallback
        self.amd_latency_ms = latency_ms
        self.amd_classified_at = datetime.now(timezone.utc)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "campaign_id": self.campaign_id,
            "contact_id": self.contact_id,
            "phone_to": str(self.phone_to),
            "status": self.status.value,
            "agent_id": self.agent_id,
            "ddi_number_id": self.ddi_number_id,
            "ddi_number": self.ddi_number,
            "conversation_id": self.conversation_id,
            "sip_call_id": self.sip_call_id,
            "duration_sec": self.duration_sec,
            "initiated_at": self.initiated_at,
            "answered_at": self.answered_at,
            "completed_at": self.completed_at,
            "audio_gcs_url": self.audio_gcs_url,
            "transcript_gcs_url": self.transcript_gcs_url,
            "transcript_summary": self.transcript_summary,
            "outcome_data": self.outcome_data,
            "error_msg": self.error_msg,
            "compliance_check": self.compliance_check,
            "amd_label": self.amd_label,
            "amd_label_name": self.amd_label_name,
            "amd_confidence": self.amd_confidence,
            "amd_rule_triggered": self.amd_rule_triggered,
            "amd_was_fallback": self.amd_was_fallback,
            "amd_latency_ms": self.amd_latency_ms,
            "amd_classified_at": self.amd_classified_at,
        }
