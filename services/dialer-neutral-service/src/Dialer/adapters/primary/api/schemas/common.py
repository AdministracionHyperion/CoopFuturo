"""Shared Pydantic schemas used across the API."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Generic, Optional, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class ErrorResponse(BaseModel):
    """Uniform error body returned by HTTPException handlers.

    FastAPI's default shape is ``{"detail": "..."}`` — our schema uses
    ``code`` + ``message`` for richer client-side handling.
    """

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "code": "NOT_FOUND",
            "message": "Campaign 'abc' was not found",
            "timestamp": "2026-04-22T20:00:00Z",
        }
    })

    code: str = Field(..., description="Machine-readable error code (UPPER_SNAKE).")
    message: str = Field(..., description="Human-readable error message in English.")
    timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="Server-side timestamp (UTC) when the error was produced.",
    )


class Page(BaseModel, Generic[T]):
    """Generic pagination envelope.

    All list endpoints that support pagination return this shape.
    """

    items: list[T]
    total: int = Field(..., description="Total number of items matching the query.")
    limit: int = Field(..., description="Page size requested by the client.")
    offset: int = Field(..., description="Zero-based offset of the first returned item.")


class MessageResponse(BaseModel):
    """Generic acceptance message for fire-and-forget endpoints."""

    message: str
    data: Optional[dict[str, Any]] = None

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "message": "Campaign started",
            "data": {"campaign_id": "c_abc123"},
        }
    })
