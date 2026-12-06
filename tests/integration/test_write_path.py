"""The write path against real Postgres and Kafka (#15).

Commit, then Kafka; versions appended, never rewritten; products pin the exact upstream
versions they were computed from.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlmodel import col

from datamesh.api.seed import seed_definitions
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
            .order_by(col(BaseDataRecord.version))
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


async def test_ingestion_appends_versions_and_never_rewrites_them(
    session_factory: SessionFactory,
    producer: CommitCheckingProducer,
    settings: Settings,
) -> None:
    ingestion = IngestionService(session_factory, producer, settings)

    first = await ingestion.ingest(payload(I, 112.5))
    [v1_before] = await _base_rows(session_factory, I)
    second = await ingestion.ingest(payload(I, 121.7, period="2026-02"))
    rows = await _base_rows(session_factory, I)

    assert (first.version, second.version) == (1, 2)
    assert [(r["version"], r["value"], r["reference_period"]) for r in rows] == [
        (1, 112.5, "2026-01"),
        (2, 121.7, "2026-02"),
    ]
    assert rows[0] == v1_before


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
    assert BaseDataUpdatedEvent.model_validate_json(record.value) == event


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
            (e["base_data_id"], e["version"])
            for e in p["asset_metadata"]["composition_lineage"]
        ]
        for p in products
    ]
    assert lineage == [[(I, 1), (S, 1)], [(I, 2), (S, 1)]]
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
        (DataProductRecalculatedEvent.model_validate_json(r.value) for r in records),
        key=lambda e: e.version,
    )
    assert events == [gdp_v1, gdp_v2]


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
