"""At-least-once consumption loop for the control plane.

Offsets are committed explicitly, never automatically: a message counts as consumed only
once its handler has finished. Messaging only; what a message *means* is the handler's
business, so this module holds no business rules.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from typing import Any

from datamesh.infrastructure import metrics

logger = logging.getLogger(__name__)

#: Processes one consumer record; raising means "not processed".
Handler = Callable[[Any], Awaitable[None]]


async def consume_at_least_once(consumer: Any, handle: Handler) -> None:
    """Hand every record to ``handle``; commit after each successful one."""
    async for message in consumer:
        try:
            await handle(message)
            # Commit only after full, successful processing (at-least-once).
            await consumer.commit()
        except Exception:
            metrics.EVENTS_FAILED.labels(topic=message.topic).inc()
            logger.exception("Failed to process message; offset NOT committed.")
