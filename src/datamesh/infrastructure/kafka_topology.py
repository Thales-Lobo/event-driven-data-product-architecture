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

# Kafka error codes: a topic the metadata does not know, and one another plane created
# between our metadata read and our create.
_UNKNOWN_TOPIC_OR_PARTITION = 3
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
    """Check each declared topic that exists against its spec, and create the others.

    Idempotent: a second call creates nothing. Returns the names it created. Raises
    ``TopologyMismatchError`` if a topic exists with another partition count or
    replication factor, or could not be created.

    One metadata snapshot decides both what exists and what it looks like, and nothing
    is re-read after a create: the broker's metadata can lag a CreateTopics by a moment,
    and the protocol has no notice of when it catches up. Nothing needs re-reading. A
    topic created here is exactly as requested, or the request fails. One that another
    plane created in the meantime came from this same declaration, in this same image.
    """
    specs = list(topics)
    admin = AIOKafkaAdminClient(bootstrap_servers=bootstrap_servers)
    await admin.start()
    try:
        described = await admin.describe_topics([spec.name for spec in specs])
        found = {topic["topic"]: topic for topic in described}
        missing = [
            spec
            for spec in specs
            if spec.name not in found
            or found[spec.name]["error_code"] == _UNKNOWN_TOPIC_OR_PARTITION
        ]
        _check([spec for spec in specs if spec not in missing], found)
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
    finally:
        await admin.close()
    return created


def _check(specs: list[TopicSpec], found: dict[str, dict[str, Any]]) -> None:
    for spec in specs:
        topic = found[spec.name]
        if topic["error_code"] != 0:
            raise TopologyMismatchError(
                f"topic {spec.name!r} could not be described (Kafka error "
                f"{topic['error_code']})"
            )
        partitions = topic["partitions"]
        replicas = {len(partition["replicas"]) for partition in partitions}
        if len(partitions) != spec.partitions or replicas != {spec.replication_factor}:
            raise TopologyMismatchError(
                f"topic {spec.name!r} has {len(partitions)} partition(s) with "
                f"{sorted(replicas)} replica(s); declared: {spec.partitions} with "
                f"{spec.replication_factor}"
            )
