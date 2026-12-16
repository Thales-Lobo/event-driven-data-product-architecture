"""The write path against real Postgres and Kafka (#15).

Commit, then Kafka; versions appended, never rewritten; products pin the exact upstream
versions they were computed from, all for the period of the event that triggered them
(ADR 0003, #37).
"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlmodel import col

from datamesh.adapters.standards import cloudevents, identity
from datamesh.adapters.standards.json_schema import SCHEMAS
from datamesh.api.seed import gdp_definition, seed_definitions
from datamesh.application.ingestion_service import IngestionService
from datamesh.application.product_service import ProductRecalculationService
from datamesh.config import Settings
from datamesh.domain.events import BaseDataUpdatedEvent, DataProductRecalculatedEvent
from datamesh.infrastructure.metrics import REGISTRY
from datamesh.infrastructure.models import BaseDataRecord, DataProductRecord

from .conftest import CommitCheckingProducer, SessionFactory, consume, payload

I = "base_industrial_production"  # noqa: E741 - the qualification's symbol
S = "base_services_revenue"
GDP = "monthly_gdp"


def _snapshot(record: Any) -> dict[str, Any]:
    return dict(record.model_dump())


async def _base_rows(factory: SessionFactory, base_data_id: str) -> list[dict[str, Any]]:
    async with factory() as session:
        rows = await session.scalars(
            select(BaseDataRecord)
            .where(col(BaseDataRecord.base_data_id) == base_data_id)
            .order_by(col(BaseDataRecord.created_at))
        )
        return [_snapshot(row) for row in rows]


async def _product_rows(factory: SessionFactory) -> list[dict[str, Any]]:
    async with factory() as session:
        rows = await session.scalars(
            select(DataProductRecord)
            .where(col(DataProductRecord.product_id) == GDP)
            .order_by(col(DataProductRecord.version))
        )
        return [_snapshot(row) for row in rows]


async def test_ingestion_numbers_revisions_within_a_period_and_never_rewrites(
    session_factory: SessionFactory,
    producer: CommitCheckingProducer,
    settings: Settings,
) -> None:
    ingestion = IngestionService(session_factory, producer, settings)

    january = await ingestion.ingest(payload(I, 112.5))
    [january_before] = await _base_rows(session_factory, I)
    february = await ingestion.ingest(payload(I, 121.7, period="2026-02"))
    revision = await ingestion.ingest(payload(I, 113.0))
    rows = await _base_rows(session_factory, I)

    # A correction of January is January's revision 2, not the series' third reading.
    assert [(e.reference_period, e.version) for e in (january, february, revision)] == [
        ("2026-01", 1),
        ("2026-02", 1),
        ("2026-01", 2),
    ]
    assert [(r["reference_period"], r["version"], r["value"]) for r in rows] == [
        ("2026-01", 1, 112.5),
        ("2026-02", 1, 121.7),
        ("2026-01", 2, 113.0),
    ]
    assert rows[0] == january_before


async def test_the_producers_declared_update_frequency_is_what_the_version_records(
    session_factory: SessionFactory,
    producer: CommitCheckingProducer,
    settings: Settings,
) -> None:
    ingestion = IngestionService(session_factory, producer, settings)

    await ingestion.ingest(payload(I, 112.5, update_frequency="weekly"))
    [row] = await _base_rows(session_factory, I)

    # Declared by the producer, never assumed by the platform (Listing 4.1, #133).
    assert row["asset_metadata"]["operational"]["update_frequency"] == "weekly"


async def test_every_stored_record_names_the_schema_its_metadata_was_written_at(
    session_factory: SessionFactory,
    producer: CommitCheckingProducer,
    settings: Settings,
) -> None:
    # ADR 0005, decision 5: a reader checks the named major before it reads a member.
    await seed_definitions(session_factory)
    ingestion = IngestionService(session_factory, producer, settings)
    recalculation = ProductRecalculationService(session_factory, producer, settings)

    await ingestion.ingest(payload(I, 112.5))
    await recalculation.recalculate_for_event(await ingestion.ingest(payload(S, 250.0)))

    stored = [
        *(await _base_rows(session_factory, I)),
        *(await _base_rows(session_factory, S)),
    ]
    assert [row["metadata_schema"] for row in stored] == [
        SCHEMAS["BaseDataMetadata"].id
    ] * 2
    [product] = await _product_rows(session_factory)
    assert product["metadata_schema"] == SCHEMAS["DataProductMetadata"].id


async def test_ingestion_publishes_a_keyed_event_only_after_the_commit(
    session_factory: SessionFactory,
    producer: CommitCheckingProducer,
    settings: Settings,
) -> None:
    event = await IngestionService(session_factory, producer, settings).ingest(
        payload(I, 112.5)
    )

    assert producer.committed_at_publish == [True]
    [record] = await consume(
        settings.kafka_bootstrap_servers, settings.topic_base_data_updated, count=1
    )
    assert record.key == I.encode()
    # A structured CloudEvent (ADR 0007): the header names the format, and the envelope
    # carries the event, the record's key and an id derived from the version announced.
    assert dict(record.headers)["content-type"] == cloudevents.CONTENT_TYPE.encode()
    assert cloudevents.parse(record.value, BaseDataUpdatedEvent) == event
    envelope = json.loads(record.value)
    assert envelope["partitionkey"] == I
    assert envelope["id"] == identity.control_plane_event_uri(
        settings.catalog_base_uri, "base_data.updated", I, "2026-01", 1
    )


async def test_recalculation_pins_the_exact_upstream_versions(
    session_factory: SessionFactory,
    producer: CommitCheckingProducer,
    settings: Settings,
) -> None:
    await seed_definitions(session_factory)
    ingestion = IngestionService(session_factory, producer, settings)
    recalculation = ProductRecalculationService(session_factory, producer, settings)

    await ingestion.ingest(payload(I, 112.5))
    [gdp_v1] = await recalculation.recalculate_for_event(
        await ingestion.ingest(payload(S, 340.8))
    )
    [product_v1_before] = await _product_rows(session_factory)
    [gdp_v2] = await recalculation.recalculate_for_event(
        await ingestion.ingest(payload(I, 121.7))
    )
    products = await _product_rows(session_factory)

    assert [(p["version"], p["value"]) for p in products] == [(1, 249.48), (2, 253.16)]
    assert products[0] == product_v1_before
    lineage = [
        [
            (e["base_data_id"], e["reference_period"], e["version"])
            for e in p["asset_metadata"]["composition_lineage"]
        ]
        for p in products
    ]
    jan = "2026-01"
    assert lineage == [[(I, jan, 1), (S, jan, 1)], [(I, jan, 2), (S, jan, 1)]]
    assert [p["reference_period"] for p in products] == [jan, jan]
    assert [
        (p["asset_metadata"]["triggered_by"], p["asset_metadata"]["triggered_by_version"])
        for p in products
    ] == [(S, 1), (I, 2)]
    assert [
        (e["rule_id"], e["rule_version"]) for e in (p["asset_metadata"] for p in products)
    ] == [("calc_gdp_weighted_avg", "v2.1")] * 2

    # Three base-data events, then each product event, all published after their commit.
    assert producer.committed_at_publish == [True] * 5
    records = await consume(
        settings.kafka_bootstrap_servers,
        settings.topic_data_product_recalculated,
        count=2,
    )
    assert {r.key for r in records} == {GDP.encode()}
    events = sorted(
        (cloudevents.parse(r.value, DataProductRecalculatedEvent) for r in records),
        key=lambda e: e.version,
    )
    # Each message names the version it announces, and nothing the version holds.
    assert events == [gdp_v1.event(), gdp_v2.event()]


async def test_gdp_says_why_the_law_of_its_services_input_stops_at_it(
    session_factory: SessionFactory,
    producer: CommitCheckingProducer,
    settings: Settings,
) -> None:
    # §2.7's scenario, on the definition the platform ships (ADR 0011).
    await seed_definitions(session_factory)
    ingestion = IngestionService(session_factory, producer, settings)
    recalculation = ProductRecalculationService(session_factory, producer, settings)

    await ingestion.ingest(payload(I, 112.5))
    await recalculation.recalculate_for_event(
        await ingestion.ingest(payload(S, 340.8, laws=["lgpd"]))
    )

    [product] = await _product_rows(session_factory)
    metadata = product["asset_metadata"]
    # Each entry repeats what that input version was stored with.
    assert {
        e["base_data_id"]: e["applicable_laws"] for e in metadata["composition_lineage"]
    } == {I: ["not_applicable"], S: ["lgpd"]}
    assert metadata["governance"]["applicable_laws"] == ["not_applicable"]
    [stopped] = metadata["laws_not_inherited"]
    assert stopped["law"] == "lgpd"
    assert stopped["reason"]


async def test_a_law_on_a_new_input_version_reaches_the_product_through_its_event(
    session_factory: SessionFactory,
    producer: CommitCheckingProducer,
    settings: Settings,
) -> None:
    # A definition that says nothing about the law inherits it: the input's new version
    # is an event like any other, so nothing else has to propagate the obligation, and
    # the product is recomputed rather than refused (ADR 0011, decision 7).
    silent = gdp_definition()
    silent.laws_not_inherited = []
    async with session_factory() as session:
        session.add(silent)
        await session.commit()
    ingestion = IngestionService(session_factory, producer, settings)
    recalculation = ProductRecalculationService(session_factory, producer, settings)

    await ingestion.ingest(payload(I, 112.5))
    await recalculation.recalculate_for_event(await ingestion.ingest(payload(S, 340.8)))
    await recalculation.recalculate_for_event(
        await ingestion.ingest(payload(S, 340.8, laws=["lgpd"]))
    )

    before, after = await _product_rows(session_factory)
    assert before["asset_metadata"]["governance"]["applicable_laws"] == ["not_applicable"]
    assert after["asset_metadata"]["governance"]["applicable_laws"] == ["lgpd"]
    assert after["asset_metadata"]["laws_not_inherited"] == []
    assert before["value"] == after["value"]


async def test_a_product_with_a_missing_input_is_skipped_not_zeroed(
    session_factory: SessionFactory,
    producer: CommitCheckingProducer,
    settings: Settings,
) -> None:
    await seed_definitions(session_factory)
    labels = {"product_id": GDP, "reason": "incomplete_dependencies"}
    skipped_before = REGISTRY.get_sample_value(
        "datamesh_recalculations_skipped_total", labels
    )

    trigger = await IngestionService(session_factory, producer, settings).ingest(
        payload(I, 112.5)
    )
    emitted = await ProductRecalculationService(
        session_factory, producer, settings
    ).recalculate_for_event(trigger)

    assert emitted == []
    assert await _product_rows(session_factory) == []
    skipped_after = REGISTRY.get_sample_value(
        "datamesh_recalculations_skipped_total", labels
    )
    assert (skipped_after or 0) - (skipped_before or 0) == 1


async def test_recalculation_reads_only_the_triggering_period(
    session_factory: SessionFactory,
    producer: CommitCheckingProducer,
    settings: Settings,
) -> None:
    await seed_definitions(session_factory)
    ingestion = IngestionService(session_factory, producer, settings)
    recalculation = ProductRecalculationService(session_factory, producer, settings)
    for reading in (
        payload(I, 112.5),
        payload(S, 340.8),
        payload(S, 352.1, period="2026-02"),
        payload(S, 355.0, period="2026-02"),
        payload(I, 121.7, period="2026-02"),
    ):
        await ingestion.ingest(reading)

    # February is the latest period of both series, and February services even has the
    # highest version number; a correction of January must still be combined with
    # January's services figure, and recompute January only.
    [event] = await recalculation.recalculate_for_event(
        await ingestion.ingest(payload(I, 113.0))
    )
    [product] = await _product_rows(session_factory)

    assert (event.reference_period, event.value) == ("2026-01", 249.68)
    assert product["reference_period"] == "2026-01"
    assert [
        (e["base_data_id"], e["reference_period"], e["version"])
        for e in product["asset_metadata"]["composition_lineage"]
    ] == [(I, "2026-01", 2), (S, "2026-01", 1)]
    assert product["asset_metadata"]["reference_period"] == "2026-01"


async def test_a_period_without_every_input_publishes_no_product(
    session_factory: SessionFactory,
    producer: CommitCheckingProducer,
    settings: Settings,
) -> None:
    await seed_definitions(session_factory)
    ingestion = IngestionService(session_factory, producer, settings)
    recalculation = ProductRecalculationService(session_factory, producer, settings)
    labels = {"product_id": GDP, "reason": "incomplete_dependencies"}
    skipped_before = REGISTRY.get_sample_value(
        "datamesh_recalculations_skipped_total", labels
    )
    await ingestion.ingest(payload(I, 112.5))
    await recalculation.recalculate_for_event(await ingestion.ingest(payload(S, 340.8)))
    [january] = await _product_rows(session_factory)

    # February industrial production with no February services: under latest-wins this
    # would have published a "February" GDP built from January's services (D-010).
    emitted = await recalculation.recalculate_for_event(
        await ingestion.ingest(payload(I, 121.7, period="2026-02"))
    )

    assert emitted == []
    assert await _product_rows(session_factory) == [january]
    skipped_after = REGISTRY.get_sample_value(
        "datamesh_recalculations_skipped_total", labels
    )
    assert (skipped_after or 0) - (skipped_before or 0) == 1


def _version(kind: str, asset_id: str, period: str) -> float | None:
    labels = {"kind": kind, "asset_id": asset_id, "reference_period": period}
    return REGISTRY.get_sample_value("datamesh_asset_version", labels)


async def test_a_later_period_does_not_move_an_earlier_periods_version_back(
    session_factory: SessionFactory,
    producer: CommitCheckingProducer,
    settings: Settings,
) -> None:
    # The issue's order (#113): January's second version, then February's first. With one
    # series per asset, February's v1 set it back from 2 to 1.
    await seed_definitions(session_factory)
    ingestion = IngestionService(session_factory, producer, settings)
    recalculation = ProductRecalculationService(session_factory, producer, settings)
    await ingestion.ingest(payload(S, 340.8))
    for reading in (
        payload(I, 112.5),
        payload(I, 113.0),
        payload(S, 352.1, period="2026-02"),
        payload(I, 121.7, period="2026-02"),
    ):
        await recalculation.recalculate_for_event(await ingestion.ingest(reading))

    assert [_version("base_data", I, p) for p in ("2026-01", "2026-02")] == [2.0, 1.0]
    assert [_version("data_product", GDP, p) for p in ("2026-01", "2026-02")] == [
        2.0,
        1.0,
    ]
