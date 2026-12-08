"""Control-plane events as CloudEvents 1.0.2, in structured content mode (ADR 0004).

The domain events are what the platform reasons about; this module is how they travel.
Each message is one JSON document, ``application/cloudevents+json``, holding the
context attributes and the event's data together (the Kafka protocol binding's
structured mode). One schema validation therefore covers the whole message, and a
copy of it (a dead-letter topic, a log) keeps its envelope without its headers.

The attributes carry what the domain event already knows, nothing new:

- ``id`` is the event's derived URI (``identity.control_plane_event_uri``): a function
  of the key of the version it announces, as run ids are. A re-sent notification of
  one version has the same ``source`` and ``id``, which CloudEvents lets a consumer
  treat as a duplicate.
- ``subject`` is the URI of the version announced, which the catalog serves: the thin
  event says where its value is.
- ``partitionkey`` (the Partitioning extension) is the entity id, the record's Kafka key,
  so a copy of the message outside its topic still says how it was ordered.
- ``type`` is the domain event's type under a reverse-DNS prefix, as the specification
  recommends: ``org.w3id.edp`` mirrors the platform's ``edp:`` namespace
  (``https://w3id.org/edp#``), a placeholder until it is registered.
- ``time`` is when the version was written, and ``data`` is the rest of the domain
  event: the version's key.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from datamesh.adapters.standards import identity
from datamesh.domain.events import BaseDataUpdatedEvent, DataProductRecalculatedEvent

#: The ``content-type`` of the Kafka record: the JSON event format, structured mode.
CONTENT_TYPE = "application/cloudevents+json; charset=UTF-8"

#: Reverse-DNS form of ``https://w3id.org/edp``, the platform's namespace.
TYPE_PREFIX = "org.w3id.edp."

#: The platform service that writes each kind of event, as a ``prov:Agent`` slug.
_SOURCES = {
    "base_data.updated": "ingestion-service",
    "data_product.recalculated": "orchestrator",
}

type ControlPlaneEvent = BaseDataUpdatedEvent | DataProductRecalculatedEvent


class _Envelope(BaseModel):
    """A structured CloudEvent as this platform writes it, and nothing else."""

    model_config = ConfigDict(extra="forbid")

    specversion: Literal["1.0"]
    id: str
    source: str
    type: str
    subject: str
    time: datetime
    datacontenttype: Literal["application/json"]
    partitionkey: str
    data: dict[str, Any]


def _key(event: ControlPlaneEvent, base: str) -> tuple[str, str]:
    """The entity id the event is about, and the URI of the version it announces."""
    if isinstance(event, BaseDataUpdatedEvent):
        return event.base_data_id, identity.base_data_version_uri(
            base, event.base_data_id, event.reference_period, event.version
        )
    return event.product_id, identity.product_version_uri(
        base, event.product_id, event.reference_period, event.version
    )


def envelope(event: ControlPlaneEvent, base: str) -> dict[str, Any]:
    """The structured CloudEvent that carries ``event``."""
    entity_id, version_uri = _key(event, base)
    data = event.model_dump(mode="json")
    event_type = data.pop("event_type")
    time = data.pop("occurred_at")
    return {
        "specversion": "1.0",
        "id": identity.control_plane_event_uri(
            base, event_type, entity_id, event.reference_period, event.version
        ),
        "source": identity.agent_uri(base, _SOURCES[event_type]),
        "type": TYPE_PREFIX + event_type,
        "subject": version_uri,
        "time": time,
        "datacontenttype": "application/json",
        "partitionkey": entity_id,
        "data": data,
    }


def parse[E: (BaseDataUpdatedEvent, DataProductRecalculatedEvent)](
    message: bytes | str, model: type[E]
) -> E:
    """The domain event a structured CloudEvent carries.

    Raises ``pydantic.ValidationError`` for anything else: a message that is not a
    CloudEvent as the platform writes it, or one of another type. The orchestrator
    retries a failed message in place, so a malformed one is never skipped silently.
    """
    received = _Envelope.model_validate_json(message)
    # A type outside the platform's prefix maps to no domain type, so it fails the
    # model's literal like a type of the other kind does.
    prefixed = received.type.startswith(TYPE_PREFIX)
    return model.model_validate(
        {
            **received.data,
            "event_type": received.type.removeprefix(TYPE_PREFIX) if prefixed else None,
            "occurred_at": received.time,
        }
    )
