"""The Kafka topology, declared rather than left to the broker.

Each topic the platform uses is declared here with its partition count and replication
factor. Every process that produces or consumes applies the declaration before it does
(the api's lifespan, the orchestrator's startup), as each already does for the schema:
whichever starts first creates the topics, the other finds them. The broker's
auto-creation is off (``docker-compose.yml``), so a topic missing from this declaration
fails loudly instead of appearing with the broker's defaults.

Why the partition count matters: messages are keyed by entity id, so one entity's events
share a partition and are consumed in order. With one partition that would hold whatever
the key; with three it holds only because of the key, and
``tests/integration/test_topology.py`` proves it. Three is also how many orchestrator
replicas one consumer group can keep busy.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from aiokafka.admin import AIOKafkaAdminClient, NewTopic

from datamesh.config import Settings

#: Partitions per control-plane topic.
PARTITIONS = 3

#: One broker in development and CI, so one replica. A production cluster would declare
#: three, with ``min.insync.replicas=2``, so that ``acks="all"`` survives losing a broker.
REPLICATION_FACTOR = 1

# Kafka error code: another process created the topic between our list and our create.
_TOPIC_ALREADY_EXISTS = 36


@dataclass(frozen=True)
class TopicSpec:
    """One declared topic."""

    name: str
    partitions: int
    replication_factor: int


class TopologyMismatchError(RuntimeError):
    """A topic exists, but not as declared. Never repaired in place: adding partitions
    would move keys to other partitions, and an entity's next event could overtake the
    ones still waiting on its old partition."""


def declared_topics(settings: Settings) -> tuple[TopicSpec, ...]:
    """Every topic the platform produces to or consumes from, as it must exist."""
    return (
        TopicSpec(settings.topic_base_data_updated, PARTITIONS, REPLICATION_FACTOR),
        TopicSpec(
            settings.topic_data_product_recalculated, PARTITIONS, REPLICATION_FACTOR
        ),
    )


async def apply_topology(
    bootstrap_servers: str, topics: Iterable[TopicSpec]
) -> list[str]:
    """Create each declared topic that is missing, then check every one against its spec.

    Idempotent: a second call creates nothing. Returns the names it created. Raises
    ``TopologyMismatchError`` if a topic exists with another partition count or
    replication factor, or could not be created.
    """
    specs = list(topics)
    admin = AIOKafkaAdminClient(bootstrap_servers=bootstrap_servers)
    await admin.start()
    try:
        existing = set(await admin.list_topics())
        missing = [spec for spec in specs if spec.name not in existing]
        created: list[str] = []
        if missing:
            response = await admin.create_topics(
                [
                    NewTopic(spec.name, spec.partitions, spec.replication_factor)
                    for spec in missing
                ]
            )
            for name, error_code, *_ in response.topic_errors:
                if error_code == 0:
                    created.append(name)
                elif error_code != _TOPIC_ALREADY_EXISTS:
                    raise TopologyMismatchError(
                        f"topic {name!r} could not be created (Kafka error {error_code})"
                    )
        described = await admin.describe_topics([spec.name for spec in specs])
    finally:
        await admin.close()
    _check(specs, described)
    return created


def _check(specs: list[TopicSpec], described: list[dict[str, Any]]) -> None:
    found = {topic["topic"]: topic for topic in described}
    for spec in specs:
        topic = found.get(spec.name)
        if topic is None or topic["error_code"] != 0:
            raise TopologyMismatchError(f"topic {spec.name!r} does not exist")
        partitions = topic["partitions"]
        replicas = {len(partition["replicas"]) for partition in partitions}
        if len(partitions) != spec.partitions or replicas != {spec.replication_factor}:
            raise TopologyMismatchError(
                f"topic {spec.name!r} has {len(partitions)} partition(s) with "
                f"{sorted(replicas)} replica(s); declared: {spec.partitions} with "
                f"{spec.replication_factor}"
            )
