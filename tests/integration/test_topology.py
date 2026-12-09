"""The declared Kafka topology (#142), and the per-entity ordering it makes load-bearing.

Messages are keyed by entity id so that one entity's events share a partition and are
consumed in the order they were written. On one partition that would hold whatever the
key; on the declared topology, more than one partition, it holds only because of the key.
"""

from __future__ import annotations

import uuid
from collections import defaultdict

import pytest
from aiokafka import AIOKafkaProducer
from aiokafka.admin import AIOKafkaAdminClient
from aiokafka.errors import KafkaError

from datamesh.adapters.standards import cloudevents
from datamesh.application.ingestion_service import IngestionService
from datamesh.config import Settings
from datamesh.domain.events import BaseDataUpdatedEvent
from datamesh.infrastructure.kafka_topology import (
    PARTITIONS,
    REPLICATION_FACTOR,
    TopicSpec,
    TopologyMismatchError,
    apply_topology,
    declared_topics,
)

from .conftest import CommitCheckingProducer, SessionFactory, consume, payload

#: Enough entities that their keys spread over more than one partition.
ENTITIES = [f"base_entity_{n}" for n in range(8)]
#: Each entity's readings, in the order written: a correction of January comes last.
PERIODS = ("2026-01", "2026-02", "2026-01")


async def test_the_declared_topics_have_more_than_one_partition_and_apply_idempotently(
    kafka_bootstrap: str, settings: Settings
) -> None:
    # The settings fixture applied the declaration already; a second pass creates nothing.
    assert await apply_topology(kafka_bootstrap, declared_topics(settings)) == []

    admin = AIOKafkaAdminClient(bootstrap_servers=kafka_bootstrap)
    await admin.start()
    try:
        described = await admin.describe_topics(
            [spec.name for spec in declared_topics(settings)]
        )
    finally:
        await admin.close()
    assert PARTITIONS > 1
    assert sorted(len(topic["partitions"]) for topic in described) == [PARTITIONS] * 2


async def test_an_existing_topic_unlike_its_declaration_is_refused_not_repaired(
    kafka_bootstrap: str,
) -> None:
    name = f"mismatch.{uuid.uuid4().hex[:8]}"
    await apply_topology(kafka_bootstrap, [TopicSpec(name, 1, REPLICATION_FACTOR)])
    # A record written to it means the broker's metadata has the topic: the producer
    # itself waits for that. Only then is it a topic that exists, not one being created.
    producer = AIOKafkaProducer(bootstrap_servers=kafka_bootstrap)
    await producer.start()
    try:
        await producer.send_and_wait(name, b"x")
    finally:
        await producer.stop()

    with pytest.raises(TopologyMismatchError, match="has 1 partition"):
        await apply_topology(
            kafka_bootstrap, [TopicSpec(name, PARTITIONS, REPLICATION_FACTOR)]
        )


async def test_an_undeclared_topic_fails_instead_of_appearing(
    kafka_bootstrap: str,
) -> None:
    producer = AIOKafkaProducer(
        bootstrap_servers=kafka_bootstrap, request_timeout_ms=2000
    )
    await producer.start()
    try:
        with pytest.raises(KafkaError):
            await producer.send_and_wait(f"undeclared.{uuid.uuid4().hex[:8]}", b"x")
    finally:
        await producer.stop()


async def test_each_entitys_events_share_one_partition_in_the_order_written(
    session_factory: SessionFactory,
    producer: CommitCheckingProducer,
    settings: Settings,
) -> None:
    ingestion = IngestionService(session_factory, producer, settings)
    written: dict[str, list[tuple[str, int]]] = defaultdict(list)
    # Interleaved, so no entity's events are contiguous on the topic.
    for period in PERIODS:
        for entity in ENTITIES:
            event = await ingestion.ingest(payload(entity, 1.0, period=period))
            written[entity].append((event.reference_period, event.version))

    records = await consume(
        settings.kafka_bootstrap_servers,
        settings.topic_base_data_updated,
        len(ENTITIES) * len(PERIODS),
    )
    partitions: dict[str, set[int]] = defaultdict(set)
    read: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for record in sorted(records, key=lambda r: (r.partition, r.offset)):
        event = cloudevents.parse(record.value, BaseDataUpdatedEvent)
        assert record.key == event.base_data_id.encode()
        partitions[event.base_data_id].add(record.partition)
        read[event.base_data_id].append((event.reference_period, event.version))

    # More than one partition is used, so the order below is the key's doing.
    assert len(set().union(*partitions.values())) > 1
    assert all(len(used) == 1 for used in partitions.values())
    assert read == written
