"""PostgreSQL implementation of the idempotency store contract."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

import asyncpg

from core.domain.idempotency import (
    IdempotencyConflictError,
    IdempotencyRecord,
    IdempotencyStatus,
)
from core.ports.i_idempotency_store import IIdempotencyStore


class PostgresIdempotencyStore(IIdempotencyStore):
    def __init__(self, pool: asyncpg.Pool):
        self._pool = pool

    async def claim_key(
        self,
        *,
        idempotency_key: str,
        scope: str,
        request_hash: str,
        expires_at: datetime,
    ) -> IdempotencyRecord:
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                INSERT INTO dialer_idempotency_keys (
                    idempotency_key, scope, status, request_hash, expires_at
                )
                VALUES ($1, $2, 'claimed', $3, $4)
                ON CONFLICT (scope, idempotency_key) DO NOTHING
                RETURNING *
                """,
                idempotency_key,
                scope,
                request_hash,
                expires_at,
            )
            if row:
                return self._row_to_record(dict(row))

            existing_row = await conn.fetchrow(
                """
                SELECT *
                  FROM dialer_idempotency_keys
                 WHERE scope = $1 AND idempotency_key = $2
                """,
                scope,
                idempotency_key,
            )
            existing = self._row_to_record(dict(existing_row)) if existing_row else None
            if existing and existing.expires_at <= datetime.now(timezone.utc):
                row = await conn.fetchrow(
                    """
                    UPDATE dialer_idempotency_keys
                       SET status = 'claimed',
                           request_hash = $3,
                           response_json = NULL,
                           expires_at = $4,
                           updated_at = NOW()
                     WHERE scope = $1
                       AND idempotency_key = $2
                       AND expires_at <= NOW()
                    RETURNING *
                    """,
                    scope,
                    idempotency_key,
                    request_hash,
                    expires_at,
                )
                if row:
                    return self._row_to_record(dict(row))

                existing = await self.find_existing(
                    scope=scope,
                    idempotency_key=idempotency_key,
                )
            if existing and existing.request_hash != request_hash:
                raise IdempotencyConflictError(
                    "idempotency key already used for a different request"
                )
            if existing:
                return existing
            raise RuntimeError("idempotency claim failed without an existing row")

    async def mark_completed(
        self,
        *,
        scope: str,
        idempotency_key: str,
        response_json: dict[str, Any],
    ) -> IdempotencyRecord:
        return await self._mark(
            scope=scope,
            idempotency_key=idempotency_key,
            status=IdempotencyStatus.COMPLETED,
            response_json=response_json,
        )

    async def mark_failed(
        self,
        *,
        scope: str,
        idempotency_key: str,
        response_json: dict[str, Any] | None = None,
    ) -> IdempotencyRecord:
        return await self._mark(
            scope=scope,
            idempotency_key=idempotency_key,
            status=IdempotencyStatus.FAILED,
            response_json=response_json,
        )

    async def find_existing(
        self,
        *,
        scope: str,
        idempotency_key: str,
    ) -> IdempotencyRecord | None:
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT *
                  FROM dialer_idempotency_keys
                 WHERE scope = $1 AND idempotency_key = $2
                """,
                scope,
                idempotency_key,
            )
        return self._row_to_record(dict(row)) if row else None

    async def _mark(
        self,
        *,
        scope: str,
        idempotency_key: str,
        status: IdempotencyStatus,
        response_json: dict[str, Any] | None,
    ) -> IdempotencyRecord:
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                UPDATE dialer_idempotency_keys
                   SET status = $3,
                       response_json = $4::jsonb,
                       updated_at = NOW()
                 WHERE scope = $1 AND idempotency_key = $2
                RETURNING *
                """,
                scope,
                idempotency_key,
                status.value,
                json.dumps(response_json or {}),
            )
        if not row:
            raise KeyError("idempotency key not found")
        return self._row_to_record(dict(row))

    @staticmethod
    def _row_to_record(row: dict[str, Any]) -> IdempotencyRecord:
        response_json = row.get("response_json")
        if isinstance(response_json, str):
            response_json = json.loads(response_json)
        return IdempotencyRecord(
            id=str(row["id"]),
            idempotency_key=row["idempotency_key"],
            scope=row["scope"],
            status=IdempotencyStatus(row["status"]),
            request_hash=row["request_hash"],
            response_json=response_json,
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            expires_at=row["expires_at"],
        )
