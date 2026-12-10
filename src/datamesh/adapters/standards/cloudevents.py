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
  recommends: the reverse-DNS form of the platform's namespace (ADR 0006).
- ``time`` is when the version was written, and ``data`` is the rest of the domain
  event: the version's key.
- ``dataschema`` is the ``$id`` of the JSON Schema of ``data`` at the version this code
  writes, which resolves to that schema (ADR 0005).

Reading is open (ADR 0005, ``docs/SPEC.md``, "Readers"): ``parse`` discards attributes and
data members it does not know, such as a CloudEvents extension, validates the rest as
strictly as it was written, and refuses a ``dataschema`` of a major version it does not
know.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from datamesh.adapters.standards import identity
from datamesh.adapters.standards.json_schema import (
    EVENT_ATTRIBUTES,
    SCHEMAS,
    Schema,
    named_schema,
    read_open,
)
from datamesh.adapters.standards.namespaces import EVENT_TYPE_PREFIX
from datamesh.domain.events import BaseDataUpdatedEvent, DataProductRecalculatedEvent

#: The ``content-type`` of the Kafka record: the JSON event format, structured mode.
CONTENT_TYPE = "application/cloudevents+json; charset=UTF-8"

#: Every event ``type`` starts with this, the namespace's reverse-DNS form (ADR 0006).
TYPE_PREFIX = EVENT_TYPE_PREFIX

#: The platform service that writes each kind of event, as a ``prov:Agent`` slug.
_SOURCES = {
    "base_data.updated": "ingestion-service",
    "data_product.recalculated": "orchestrator",
}

#: The schema of each kind of event's ``data``.
_DATA_SCHEMAS: dict[str, Schema] = {
    "base_data.updated": SCHEMAS["BaseDataUpdated"],
    "data_product.recalculated": SCHEMAS["DataProductRecalculated"],
}

type ControlPlaneEvent = BaseDataUpdatedEvent | DataProductRecalculatedEvent


class UnknownSchemaError(ValueError):
    """An event whose ``dataschema`` this reader cannot read: another schema, or another
    major version, in which a member it knows may have changed meaning."""


class _Envelope(BaseModel):
    """A structured CloudEvent as this platform writes it: closed, so read through
    ``read_open``, which discards what it does not declare."""

    model_config = ConfigDict(extra="forbid")

    specversion: Literal["1.0"]
    id: str
    source: str
    type: str
    subject: str
    time: datetime
    datacontenttype: Literal["application/json"]
    #: Absent from events written before #25, which are at version 1.0.0 of their schema.
    dataschema: str | None = None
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
    event_type, time = (data.pop(attribute) for attribute in EVENT_ATTRIBUTES)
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
        "dataschema": _DATA_SCHEMAS[event_type].id,
        "partitionkey": entity_id,
        "data": data,
    }


def parse[E: (BaseDataUpdatedEvent, DataProductRecalculatedEvent)](
    message: bytes | str, model: type[E]
) -> E:
    """The domain event a structured CloudEvent carries, read as an open reader reads it.

    In ``docs/SPEC.md``'s order: the ``dataschema`` must name a major version this reader
    knows, else ``UnknownSchemaError``; unknown attributes and data members are discarded;
    the rest is validated strictly, else pydantic's ``ValidationError`` (a message that is
    not a CloudEvent as the platform writes it, or one of another type). Both are
    ``ValueError``s. The orchestrator retries a failed message in place, so none is
    skipped silently.
    """
    received = read_open(_Envelope, json.loads(message))
    expected = _DATA_SCHEMAS[model.model_fields["event_type"].default]
    named = (
        (expected.name, 1)
        if received.dataschema is None
        else named_schema(received.dataschema)
    )
    if named != (expected.name, expected.major):
        raise UnknownSchemaError(
            f"{received.dataschema or 'no dataschema (1.0.0)'}: this reader knows major"
            f" version {expected.major} of {expected.name} only"
        )
    # A type outside the platform's prefix maps to no domain type, so it fails the
    # model's literal like a type of the other kind does.
    prefixed = received.type.startswith(TYPE_PREFIX)
    return read_open(
        model,
        {
            **received.data,
            "event_type": received.type.removeprefix(TYPE_PREFIX) if prefixed else None,
            "occurred_at": received.time,
        },
    )
