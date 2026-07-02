"""Pydantic schemas for the /api/auth routes."""

from __future__ import annotations

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    """Credentials submitted by the login form."""

    username: str = Field(
        ...,
        min_length=1,
        max_length=128,
        description="Login username.",
        examples=["admin"],
    )
    password: str = Field(
        ...,
        min_length=1,
        max_length=256,
        description="Plain-text password — verified against the bcrypt hash.",
        examples=["S3cure-p@ss-w0rd!"],
    )


class TokenResponse(BaseModel):
    """Issued on successful authentication."""

    access_token: str = Field(
        ..., description="Signed JWT. Also set as an HttpOnly cookie.",
    )
    token_type: str = Field(
        default="bearer",
        description='Always ``"bearer"`` — use as ``Authorization: Bearer <token>``.',
    )
    expires_in: int = Field(
        ...,
        description="Lifetime in seconds from the moment of issuance.",
        examples=[28800],
    )


class UserResponse(BaseModel):
    """Represents the currently authenticated principal."""

    username: str = Field(..., description="Login username.", examples=["admin"])
    authenticated: bool = Field(
        default=True,
        description=(
            "``False`` only when auth is explicitly disabled (no "
            "``AUTH_JWT_SECRET`` configured) and the API is running in "
            "anonymous-allowed mode — never the case in production."
        ),
    )
