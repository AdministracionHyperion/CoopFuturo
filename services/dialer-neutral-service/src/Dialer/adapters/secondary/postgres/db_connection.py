"""Database connection with automatic failover.

Tries primary DB first. If it fails within 3 seconds, falls back to secondary.
Creates the database if it doesn't exist.
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Optional

import asyncpg

logger = logging.getLogger(__name__)


async def create_database_if_not_exists(
    host: str, port: int, user: str, password: str, db_name: str
) -> None:
    try:
        sys_conn = await asyncio.wait_for(
            asyncpg.connect(
                host=host, port=port, user=user, password=password, database="postgres"
            ),
            timeout=5,
        )
        try:
            exists = await sys_conn.fetchval(
                "SELECT 1 FROM pg_database WHERE datname=$1", db_name
            )
            if not exists:
                await sys_conn.execute(f'CREATE DATABASE "{db_name}"')
                logger.info("Created database %s on %s", db_name, host)
        finally:
            await sys_conn.close()
    except Exception:
        logger.warning("Could not check/create database %s on %s", db_name, host)


async def run_schema(pool: asyncpg.Pool) -> None:
    schema_path = Path(__file__).parent / "schema.sql"
    if not schema_path.exists():
        logger.warning("Schema file not found: %s", schema_path)
        return
    sql = schema_path.read_text(encoding="utf-8")
    statements = [s.strip() for s in sql.split(";") if s.strip()]
    async with pool.acquire() as conn:
        for stmt in statements:
            if not stmt or stmt.startswith("--"):
                continue
            try:
                await conn.execute(stmt + ";")
            except Exception as e:
                if "already exists" not in str(e).lower():
                    logger.warning("Schema statement skipped: %s", e)


async def create_pool_with_failover(
    primary_host: str,
    primary_port: int,
    fallback_host: str,
    fallback_port: int,
    db_name: str,
    user: str,
    password: str,
    fallback_password: str,
    min_size: int = 5,
    max_size: int = 20,
    primary_timeout: float = 3.0,
) -> asyncpg.Pool:
    for host, port, pwd, label in [
        (primary_host, primary_port, password, "primary"),
        (fallback_host, fallback_port, fallback_password, "fallback"),
    ]:
        try:
            await create_database_if_not_exists(host, port, user, pwd, db_name)
            pool = await asyncio.wait_for(
                asyncpg.create_pool(
                    host=host, port=port, database=db_name,
                    user=user, password=pwd,
                    min_size=min_size, max_size=max_size,
                ),
                timeout=primary_timeout if label == "primary" else 10.0,
            )
            logger.info("Connected to %s DB at %s:%d", label, host, port)
            await run_schema(pool)
            return pool
        except Exception as e:
            logger.warning("Failed to connect to %s DB (%s:%d): %s", label, host, port, e)

    raise ConnectionError("Could not connect to any database")
