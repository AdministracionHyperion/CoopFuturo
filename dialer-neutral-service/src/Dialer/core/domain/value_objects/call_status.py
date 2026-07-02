"""Call status enum with state machine transitions."""

from __future__ import annotations

from enum import Enum


class CallStatus(str, Enum):
    QUEUED = "queued"
    INITIATED = "initiated"
    RINGING = "ringing"
    ANSWERED = "answered"
    VOICEMAIL = "voicemail"
    NO_ANSWER = "no_answer"
    FAILED = "failed"
    COMPLETED = "completed"
    DNC_SKIP = "dnc_skip"
    COMPLIANCE_SKIP = "compliance_skip"

    @property
    def is_terminal(self) -> bool:
        return self in _TERMINAL_STATES

    @property
    def allowed_transitions(self) -> frozenset[CallStatus]:
        return _TRANSITIONS.get(self, frozenset())

    def can_transition_to(self, target: CallStatus) -> bool:
        return target in self.allowed_transitions


_TERMINAL_STATES = frozenset({
    CallStatus.COMPLETED,
    CallStatus.FAILED,
    CallStatus.DNC_SKIP,
    CallStatus.COMPLIANCE_SKIP,
})

_TRANSITIONS: dict[CallStatus, frozenset[CallStatus]] = {
    CallStatus.QUEUED: frozenset({
        CallStatus.INITIATED, CallStatus.FAILED,
        CallStatus.DNC_SKIP, CallStatus.COMPLIANCE_SKIP,
    }),
    CallStatus.INITIATED: frozenset({
        CallStatus.RINGING, CallStatus.ANSWERED, CallStatus.FAILED,
        CallStatus.NO_ANSWER, CallStatus.VOICEMAIL,
    }),
    CallStatus.RINGING: frozenset({
        CallStatus.ANSWERED, CallStatus.NO_ANSWER,
        CallStatus.VOICEMAIL, CallStatus.FAILED,
    }),
    CallStatus.ANSWERED: frozenset({
        CallStatus.COMPLETED, CallStatus.FAILED,
    }),
    CallStatus.VOICEMAIL: frozenset({
        CallStatus.COMPLETED,
    }),
    CallStatus.NO_ANSWER: frozenset({
        CallStatus.COMPLETED,
    }),
}
