"""Pydantic schemas for the public demo endpoint (/api/demo/call).

The demo endpoint is deliberately minimal — one phone number per request
with an explicit consent flag. It is intended to be wired to a public
form on the customer's website so a prospect can ask for a sample call.

Validation:
    * ``phone`` must be E.164, Colombia country code (+57) for now.
    * ``consent`` MUST be ``true`` — without it the call is refused at
      the handler level with a 400.
    * ``dynamic_vars`` is passed through to the ElevenLabs agent as-is.
"""

from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


# Matches "+<country><rest>" with at least 10 digits and at most 15 (E.164).
_E164_RE = re.compile(r"^\+[1-9]\d{9,14}$")
# Colombia-only for now: "+57" + 10 digits (mobile) or 7 digits (landline).
_CO_RE = re.compile(r"^\+57\d{7,10}$")


class DemoCallRequest(BaseModel):
    """Body for ``POST /api/demo/call``."""

    phone: str = Field(
        ...,
        description=(
            "Destination number in E.164 format (starts with +). For the "
            "current demo only Colombia (+57) numbers are accepted."
        ),
        examples=["[PHONE_REDACTED]"],
    )
    consent: bool = Field(
        ...,
        description=(
            "Explicit consent from the end user. **Must be true**. The "
            "handler rejects the request with 400 otherwise. The API key "
            "operator is legally responsible for collecting this flag."
        ),
    )
    dynamic_vars: Optional[dict[str, str]] = Field(
        default=None,
        description=(
            "Optional key-value pairs forwarded verbatim to the ElevenLabs "
            "agent (for greeting personalisation, etc.). Values must be "
            "strings; objects/arrays are rejected."
        ),
    )

    @field_validator("phone")
    @classmethod
    def _validate_phone(cls, v: str) -> str:
        v = v.strip().replace(" ", "").replace("-", "")
        if not _E164_RE.match(v):
            raise ValueError(
                "phone must be E.164 (e.g. [PHONE_REDACTED]); only digits "
                "and a leading + are allowed."
            )
        if not _CO_RE.match(v):
            raise ValueError(
                "Only Colombia numbers (+57 followed by 7-10 digits) are "
                "accepted in this demo."
            )
        return v

    @field_validator("dynamic_vars")
    @classmethod
    def _validate_vars(cls, v: Optional[dict[str, str]]) -> Optional[dict[str, str]]:
        if v is None:
            return None
        if len(v) > 20:
            raise ValueError("dynamic_vars accepts at most 20 entries.")
        for k, val in v.items():
            if not isinstance(k, str) or not isinstance(val, str):
                raise ValueError("dynamic_vars keys and values must be strings.")
            if len(k) > 64 or len(val) > 512:
                raise ValueError(
                    "dynamic_vars keys up to 64 chars; values up to 512 chars."
                )
        return v


class DemoCallResponse(BaseModel):
    """202 response body for ``POST /api/demo/call``."""

    call_id: str = Field(
        ...,
        description="Internal call UUID, useful to correlate with webhooks.",
    )
    conversation_id: str = Field(
        ...,
        description="ElevenLabs conversation_id. Unique per call.",
    )
    status: Literal["initiated"] = Field(
        default="initiated",
        description="Always 'initiated' — the call is dialling now.",
    )
