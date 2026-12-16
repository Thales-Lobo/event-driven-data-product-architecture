"""The control-plane messages as CloudEvents (ADR 0007, decision 2; #24), offline.

Every message the platform writes is validated against the JSON Schema the CloudEvents
specification publishes for its JSON event format, pinned at the release implemented
(``scripts/pin_cloudevents_schema.py``). The schema leaves its formats to the reader, so
the RFC 3339 time and the URI source are checked here. Beyond the format, the tests check
what the platform relies on:

- the ``id`` is derived from the version announced, so a re-sent notification is a
  duplicate a consumer can recognize, and it is the trigger PROV-O names;
- the envelope carries the Kafka key, and a subject the catalog serves;
- what the orchestrator reads back is the domain event that was sent, and anything
  else is rejected rather than half-read;
- every message names the schema of its data, which validates it, and reading is open
  (ADR 0005): unknown attributes and members are discarded, known ones validated strictly,
  and a major version the reader does not know is refused.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import pytest
from jsonschema import Draft7Validator, Draft202012Validator
from pydantic import ValidationError

from datamesh.adapters.standards import cloudevents, identity, prov
from datamesh.adapters.standards.json_schema import (
    REPOSITORY_URL,
    SCHEMAS,
    UnknownSchemaError,
)
from datamesh.domain.events import BaseDataUpdatedEvent, DataProductRecalculatedEvent
from datamesh.domain.metadata import (
    BusinessMetadata,
    CompositionLineageEntry,
    DataProductMetadata,
    GovernanceMetadata,
    OperationalMetadata,
    TechnicalMetadata,
)

BASE = "http://catalog.test"
AT = datetime(2026, 3, 1, 8, 0, tzinfo=UTC)
SCHEMA = Path(__file__).parent / "cloudevents_schemas" / "v1.0.2" / "cloudevents.json"

UPDATED = BaseDataUpdatedEvent(
    base_data_id="base_industrial_production",
    reference_period="2026-01",
    version=2,
    occurred_at=AT,
)
RECALCULATED = DataProductRecalculatedEvent(
    product_id="monthly_gdp", reference_period="2026-01", version=2, occurred_at=AT
)
EVENTS = [UPDATED, RECALCULATED]


def _wire(event: BaseDataUpdatedEvent | DataProductRecalculatedEvent) -> bytes:
    """The record value the producer writes for ``event``."""
    return json.dumps(cloudevents.envelope(event, BASE)).encode()


@pytest.mark.parametrize("event", EVENTS, ids=lambda e: e.event_type)
def test_every_message_is_a_valid_cloudevent(
    event: BaseDataUpdatedEvent | DataProductRecalculatedEvent,
) -> None:
    message = json.loads(_wire(event))
    validator = Draft7Validator(json.loads(SCHEMA.read_text(encoding="utf-8")))

    assert [e.message for e in validator.iter_errors(message)] == []
    assert message["specversion"] == "1.0"
    assert message["datacontenttype"] == "application/json"
    # The formats the schema names but does not check without optional packages.
    assert datetime.fromisoformat(message["time"]) == AT
    assert urlparse(message["source"]).scheme == "http"
    # The specification recommends a reverse-DNS prefix on the type.
    assert message["type"] == (
        f"org.w3id.event-driven-data-product-architecture.{event.event_type}"
    )


@pytest.mark.parametrize("event", EVENTS, ids=lambda e: e.event_type)
def test_the_message_is_the_event_and_reads_back_as_it(
    event: BaseDataUpdatedEvent | DataProductRecalculatedEvent,
) -> None:
    message = cloudevents.envelope(event, BASE)

    # Structured mode: the data is the version's key, and nothing travels twice.
    assert message["data"] == {
        k: v
        for k, v in event.model_dump(mode="json").items()
        if k not in ("event_type", "occurred_at")
    }
    read = (
        cloudevents.parse(_wire(event), BaseDataUpdatedEvent)
        if isinstance(event, BaseDataUpdatedEvent)
        else cloudevents.parse(_wire(event), DataProductRecalculatedEvent)
    )
    assert read == event


def test_the_id_is_a_function_of_the_version_announced() -> None:
    later = UPDATED.model_copy(update={"occurred_at": AT + timedelta(minutes=5)})
    revision = UPDATED.model_copy(update={"version": 3})
    february = UPDATED.model_copy(update={"reference_period": "2026-02"})

    def event_id(event: BaseDataUpdatedEvent) -> str:
        return str(cloudevents.envelope(event, BASE)["id"])

    # Re-sent, the same version keeps its id: CloudEvents lets a consumer treat the
    # same source and id as a duplicate.
    assert event_id(later) == event_id(UPDATED)
    # Another revision, or the same revision number of another period, is another event.
    assert len({event_id(UPDATED), event_id(revision), event_id(february)}) == 3


def test_the_message_and_the_provenance_name_one_trigger() -> None:
    # The base_data.updated message on Kafka is the entity the recalculation
    # prov:wasStartedBy: one resource in both serializations, not a lookup.
    metadata = DataProductMetadata(
        technical=TechnicalMetadata(source_system="internal_orchestrator"),
        operational=OperationalMetadata(),
        business=BusinessMetadata(domain="macro", description="GDP"),
        governance=GovernanceMetadata(
            owner_domain="macro", applicable_laws=["not_applicable"]
        ),
        reference_period="2026-01",
        composition_lineage=[
            CompositionLineageEntry(
                base_data_id=UPDATED.base_data_id,
                reference_period="2026-01",
                version=2,
                timestamp_used=AT,
                applicable_laws=["not_applicable"],
            )
        ],
        laws_not_inherited=[],
        rule_id="calc_gdp_weighted_avg",
        triggered_by=UPDATED.base_data_id,
        triggered_by_version=UPDATED.version,
    )
    document = prov.product_provenance(
        base=BASE,
        product_id="monthly_gdp",
        version=1,
        value=112.5,
        created_at=AT,
        metadata=metadata,
        triggered_by=UPDATED.base_data_id,
        trigger_version=UPDATED.version,
    )
    started_by = {
        node["prov:wasStartedBy"]["@id"]
        for node in document["@graph"]
        if "prov:wasStartedBy" in node
    }

    assert started_by == {cloudevents.envelope(UPDATED, BASE)["id"]}


@pytest.mark.parametrize(
    ("event", "key", "version_uri"),
    [
        (
            UPDATED,
            "base_industrial_production",
            identity.base_data_version_uri(
                BASE, "base_industrial_production", "2026-01", 2
            ),
        ),
        (
            RECALCULATED,
            "monthly_gdp",
            identity.product_version_uri(BASE, "monthly_gdp", "2026-01", 2),
        ),
    ],
    ids=["base_data.updated", "data_product.recalculated"],
)
def test_the_envelope_carries_its_key_and_where_the_version_is(
    event: BaseDataUpdatedEvent | DataProductRecalculatedEvent,
    key: str,
    version_uri: str,
) -> None:
    message = cloudevents.envelope(event, BASE)
    # The Kafka key, so a copy outside its topic still says how it was ordered.
    assert message["partitionkey"] == key
    # The thin event says where its value is: the version's URI, which the catalog serves.
    assert message["subject"] == version_uri


def _tampered(**changes: Any) -> bytes:
    return json.dumps({**cloudevents.envelope(UPDATED, BASE), **changes}).encode()


def _with_data(**changes: Any) -> bytes:
    message = cloudevents.envelope(UPDATED, BASE)
    return _tampered(data={**message["data"], **changes})


def _without(attribute: str) -> bytes:
    message = cloudevents.envelope(UPDATED, BASE)
    del message[attribute]
    return json.dumps(message).encode()


def _schema_version(version: str, name: str = "BaseDataUpdated") -> str:
    return f"{REPOSITORY_URL}/docs/schemas/edp/{version}/{name}.json"


@pytest.mark.parametrize("event", EVENTS, ids=lambda e: e.event_type)
def test_every_message_names_the_schema_that_validates_its_data(
    event: BaseDataUpdatedEvent | DataProductRecalculatedEvent,
) -> None:
    message = cloudevents.envelope(event, BASE)
    name = (
        "BaseDataUpdated"
        if event.event_type == "base_data.updated"
        else ("DataProductRecalculated")
    )
    assert message["dataschema"] == SCHEMAS[name].id
    # Resolved offline: the $id is the file's URL in this repository.
    path = Path(__file__).parents[2] / message["dataschema"].removeprefix(
        f"{REPOSITORY_URL}/"
    )
    schema = json.loads(path.read_text(encoding="utf-8"))
    assert schema["$id"] == message["dataschema"]
    Draft202012Validator(schema).validate(message["data"])


@pytest.mark.parametrize(
    "message",
    [
        # A CloudEvents extension, such as the Distributed Tracing one.
        _tampered(traceparent="00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01"),
        _tampered(unknown="attribute"),
        # A member a newer minor version of the data's schema added.
        _tampered(
            dataschema=_schema_version("1-1-0"),
            data={**cloudevents.envelope(UPDATED, BASE)["data"], "note": "added in 1.1"},
        ),
        # An event written before #25 names no schema: it is at 1.0.0.
        _without("dataschema"),
    ],
    ids=["extension", "unknown attribute", "newer minor", "no dataschema"],
)
def test_what_a_reader_does_not_know_is_discarded_not_rejected(message: bytes) -> None:
    assert cloudevents.parse(message, BaseDataUpdatedEvent) == UPDATED


@pytest.mark.parametrize(
    ("message", "error"),
    [
        # An event written before #24: the domain event alone, with no envelope.
        (UPDATED.model_dump_json().encode(), ValidationError),
        # A product event read as a Base Data one: its data has another schema.
        (_wire(RECALCULATED), UnknownSchemaError),
        # The right event type outside the platform's prefix.
        (_tampered(type="base_data.updated"), ValidationError),
        (_tampered(specversion="0.3"), ValidationError),
        (_tampered(datacontenttype="text/plain"), ValidationError),
        # What the reader knows is still validated as strictly as it was written.
        (_with_data(version="two"), ValidationError),
        (_with_data(reference_period="2026-13"), ValidationError),
        # A major version the reader does not know, or a schema that is not this one.
        (_tampered(dataschema=_schema_version("2-0-0")), UnknownSchemaError),
        (
            _tampered(dataschema="https://example.org/1-0-0/BaseDataUpdated.json"),
            UnknownSchemaError,
        ),
    ],
    ids=[
        "no envelope",
        "other type",
        "unprefixed type",
        "old spec",
        "not json",
        "known member mistyped",
        "known member invalid",
        "unknown major",
        "foreign schema",
    ],
)
def test_anything_else_is_rejected_not_half_read(
    message: bytes, error: type[Exception]
) -> None:
    with pytest.raises(error):
        cloudevents.parse(message, BaseDataUpdatedEvent)
