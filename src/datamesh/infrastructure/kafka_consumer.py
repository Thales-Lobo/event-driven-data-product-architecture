"""At-least-once consumption loop for the control plane.

Offsets are committed explicitly, never automatically: a message counts as consumed only
once its handler has finished. Messaging only; what a message *means* is the handler's
business, so this module holds no business rules.

A failed message is retried in place: the loop seeks its partition back to the failed
offset and pauses before reading again. The partition's position therefore never passes
an unprocessed event, so no later commit can skip it (#13), and events after it on the
same partition (same key, same entity) wait for it, which keeps per-entity order. The
price is head-of-line blocking: a message that always fails holds its partition until a
dead-letter policy exists (M5, #49).
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from aiokafka import TopicPartition

from datamesh.infrastructure import metrics

logger = logging.getLogger(__name__)

#: Processes one consumer record; raising means "not processed".
Handler = Callable[[Any], Awaitable[None]]


async def consume_at_least_once(
    consumer: Any, handle: Handler, *, retry_pause: float
) -> None:
    """Hand every record to ``handle``; commit exactly the records it finished."""
    async for message in consumer:
        partition = TopicPartition(message.topic, message.partition)
        try:
            await handle(message)
        except Exception:
            metrics.EVENTS_FAILED.labels(topic=message.topic).inc()
            logger.exception(
                "Failed to process %s[%s] offset %s; retrying in %.2fs, offset NOT "
                "committed.",
                message.topic,
                message.partition,
                message.offset,
                retry_pause,
            )
            consumer.seek(partition, message.offset)
            await asyncio.sleep(retry_pause)
            continue
        # A committed offset is the next one to read: this record and nothing beyond it.
        await consumer.commit({partition: message.offset + 1})
