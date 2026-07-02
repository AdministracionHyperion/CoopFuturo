"""Async worker pool for managing concurrent call tasks."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any, Callable, Coroutine


@dataclass
class DispatcherStats:
    launched: int = 0
    answered: int = 0
    failed: int = 0
    voicemail: int = 0
    no_answer: int = 0
    compliance_skipped: int = 0
    current_cps: int = 0
    total_contacts: int = 0
    active_workers: int = 0

    @property
    def contact_rate(self) -> float:
        if self.launched == 0:
            return 0.0
        return self.answered / self.launched

    def record_dispatched(self) -> None:
        self.launched += 1

    def record_answered(self) -> None:
        self.answered += 1

    def record_failed(self) -> None:
        self.failed += 1

    def record_voicemail(self) -> None:
        self.voicemail += 1

    def record_no_answer(self) -> None:
        self.no_answer += 1


class WorkerPool:
    def __init__(self, max_workers: int = 500):
        self._max_workers = max_workers
        self._semaphore = asyncio.Semaphore(max_workers)
        self._active_tasks: dict[int, asyncio.Task] = {}
        self._stats = DispatcherStats()

    @property
    def stats(self) -> DispatcherStats:
        return self._stats

    @property
    def active_count(self) -> int:
        return len(self._active_tasks)

    async def submit(self, coro: Coroutine) -> asyncio.Task:
        await self._semaphore.acquire()
        task = asyncio.create_task(self._run_with_semaphore(coro))
        self._active_tasks[id(task)] = task
        task.add_done_callback(lambda t: self._active_tasks.pop(id(t), None))
        return task

    async def _run_with_semaphore(self, coro: Coroutine) -> Any:
        try:
            return await coro
        finally:
            self._semaphore.release()

    async def shutdown(self, timeout: float = 30.0) -> None:
        if self._active_tasks:
            tasks = list(self._active_tasks.values())
            done, pending = await asyncio.wait(tasks, timeout=timeout)
            for t in pending:
                t.cancel()
