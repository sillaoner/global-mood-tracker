from __future__ import annotations

import os
from typing import Awaitable, Callable

from apscheduler.schedulers.asyncio import AsyncIOScheduler


def _refresh_minutes() -> int:
    try:
        return max(1, int(os.getenv("RSS_REFRESH_MINUTES", "10")))
    except ValueError:
        return 10


_REFRESH_MINUTES = _refresh_minutes()

scheduler = AsyncIOScheduler(timezone="UTC")


def start_scheduler(refresh_fn: Callable[[], Awaitable[None]]) -> None:
    if scheduler.get_job("refresh-mood") is None:
        scheduler.add_job(
            refresh_fn,
            trigger="interval",
            minutes=_REFRESH_MINUTES,
            id="refresh-mood",
            replace_existing=True,
            coalesce=True,
            max_instances=1,
        )

    if not scheduler.running:
        scheduler.start()


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
