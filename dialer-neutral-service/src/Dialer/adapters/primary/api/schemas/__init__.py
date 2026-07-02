"""Pydantic schemas grouped by domain.

Each sub-module exports the schemas used by a single router family. Routes
should import directly from the sub-module (not from this package) to keep
circular-import risk low.

For backwards compatibility, the original ``webhook_schemas`` module keeps
exporting campaign/stats schemas that used to live there.
"""

from .common import ErrorResponse, MessageResponse, Page

__all__ = [
    "ErrorResponse",
    "MessageResponse",
    "Page",
]
