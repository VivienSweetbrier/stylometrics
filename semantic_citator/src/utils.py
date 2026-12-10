# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Christopher Vivian Duguay (A Technique)
# Commercial license available: see COMMERCIAL_LICENSE.md

import asyncio
from celery.result import AsyncResult

async def await_celery_task(async_result: AsyncResult, poll_interval: float = 0.1) -> dict:
    """
    Yields control back to the asyncio event loop while waiting for the Celery 
    worker to finish updating the Redis result backend.
    """
    while not async_result.ready():
        await asyncio.sleep(poll_interval)
    
    return async_result.get()
