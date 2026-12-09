"""At-least-once consumption against a real broker (#13, D-016).

A failed event must be processed again before anything after it on its partition, and no
commit may move the group's position past an event that was not processed.
"""

from __future__ import annotations

import asyncio
import contextlib
import uuid
from collections.abc import AsyncIterator
from typing import Any

import pytest
from aiokafka import AIOKafkaConsumer, AIOKafkaProducer

from datamesh.infrastructure.kafka_consumer import consume_at_least_once
from datamesh.infrastructure.kafka_topology import (
    PARTITIONS,
    REPLICATION_FACTOR,
    TopicSpec,
    apply_topology,
)

KEY = b"base_industrial_production"  # one key: both messages share a partition
PAUSE = 0.05  # seconds before a failed message is retried


@pytest.fixture
async def topic(kafka_bootstrap: str) -> str:
    name = f"at-least-once.{uuid.uuid4().hex[:8]}"
    await apply_topology(
        kafka_bootstrap, [TopicSpec(name, PARTITIONS, REPLICATION_FACTOR)]
    )
    producer = AIOKafkaProducer(bootstrap_servers=kafka_bootstrap)
    await producer.start()
    try:
        for value in (b"a", b"b"):
            await producer.send_and_wait(name, key=KEY, value=value)
    finally:
        await producer.stop()
    return name


@pytest.fixture
async def consumer(kafka_bootstrap: str, topic: str) -> AsyncIterator[Any]:
    consumer = AIOKafkaConsumer(
        topic,
        bootstrap_servers=kafka_bootstrap,
        group_id=f"group.{topic}",
        enable_auto_commit=False,
        auto_offset_reset="earliest",
    )
    await consumer.start()
    yield consumer
    await consumer.stop()


async def _run_until(consumer: Any, handle: Any, done: asyncio.Event) -> None:
    """Run the loop until ``done`` is set, or give up after a bounded wait."""
    loop = asyncio.create_task(consume_at_least_once(consumer, handle, retry_pause=PAUSE))
    try:
        async with asyncio.timeout(15):
            await done.wait()
    except TimeoutError:
        pass
    finally:
        loop.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await loop


async def _committed_offsets(consumer: Any) -> list[int]:
    """The group's committed offsets, over every assigned partition that has one."""
    offsets = [await consumer.committed(partition) for partition in consumer.assignment()]
    return sorted(offset for offset in offsets if offset is not None)


async def test_a_failed_event_is_retried_before_the_next_one_and_then_committed(
    consumer: Any, topic: str
) -> None:
    processed: list[bytes] = []
    failures: list[bytes] = []
    done = asyncio.Event()

    async def handle(message: Any) -> None:
        if message.value == b"a" and not failures:
            failures.append(message.value)
            raise RuntimeError("transient failure on the first attempt")
        processed.append(message.value)
        if message.value == b"b":
            done.set()

    await _run_until(consumer, handle, done)

    assert failures == [b"a"]
    assert processed == [b"a", b"b"]  # redelivered, and per-key order preserved
    assert await _committed_offsets(consumer) == [2]  # both records, on one partition


async def test_the_position_never_passes_an_event_that_keeps_failing(
    consumer: Any, topic: str
) -> None:
    attempts: list[bytes] = []
    processed: list[bytes] = []
    retried = asyncio.Event()

    async def handle(message: Any) -> None:
        if message.value == b"a":
            attempts.append(message.value)
            if len(attempts) >= 3:
                retried.set()
            raise RuntimeError("poison message")
        processed.append(message.value)

    await _run_until(consumer, handle, retried)

    assert len(attempts) >= 3  # retried, not dropped
    assert processed == []  # nothing after it on the partition overtakes it
    assert await _committed_offsets(consumer) == []  # no commit past it
