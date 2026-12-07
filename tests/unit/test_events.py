"""Control-plane event contracts: what travels on Kafka must survive the trip (no I/O)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from datamesh.domain.events import BaseDataUpdatedEvent, DataProductRecalculatedEvent
from datamesh.domain.metadata import CompositionLineageEntry

AT = datetime(2026, 3, 1, 8, 0, tzinfo=UTC)


def base_data_updated() -> BaseDataUpdatedEvent:
    return BaseDataUpdatedEvent(
        base_data_id="base_industrial_production",
        reference_period="2026-02",
        version=1,
        value=121.7,
        source_system="FIESP_Inbound_API",
        occurred_at=AT,
    )


def lineage(industrial_period: str = "2026-01") -> list[CompositionLineageEntry]:
    return [
        CompositionLineageEntry(
            base_data_id="base_industrial_production",
            reference_period=industrial_period,
            version=2,
            timestamp_used=AT,
        ),
        CompositionLineageEntry(
            base_data_id="base_services_revenue",
            reference_period="2026-01",
            version=1,
            timestamp_used=AT,
        ),
    ]


def product_recalculated() -> DataProductRecalculatedEvent:
    return DataProductRecalculatedEvent(
        product_id="monthly_gdp",
        reference_period="2026-01",
        version=2,
        value=249.68,
        triggered_by="base_industrial_production",
        composition_lineage=lineage(),
        occurred_at=AT,
    )


def test_base_data_updated_round_trips_through_json() -> None:
    event = base_data_updated()
    wire = event.model_dump_json()
    assert BaseDataUpdatedEvent.model_validate_json(wire) == event
    assert '"event_type":"base_data.updated"' in wire


def test_data_product_recalculated_round_trips_through_json() -> None:
    event = product_recalculated()
    wire = event.model_dump_json()
    assert DataProductRecalculatedEvent.model_validate_json(wire) == event
    assert '"event_type":"data_product.recalculated"' in wire


def test_an_event_cannot_claim_another_type() -> None:
    wire = (
        base_data_updated()
        .model_dump_json()
        .replace("base_data.updated", "data_product.recalculated")
    )
    with pytest.raises(ValidationError) as exc:
        BaseDataUpdatedEvent.model_validate_json(wire)
    assert exc.value.errors()[0]["type"] == "literal_error"


def test_an_event_with_an_undeclared_field_is_rejected() -> None:
    wire = base_data_updated().model_dump_json()[:-1] + ',"payload":{}}'
    with pytest.raises(ValidationError) as exc:
        BaseDataUpdatedEvent.model_validate_json(wire)
    assert exc.value.errors()[0]["type"] == "extra_forbidden"


def test_a_recalculated_event_cannot_announce_a_value_mixing_periods() -> None:
    # The event is a second serialization of the product version, so the alignment
    # invariant holds on the wire too, not only in the stored metadata.
    with pytest.raises(ValidationError) as exc:
        DataProductRecalculatedEvent(
            **{
                **product_recalculated().model_dump(),
                "composition_lineage": lineage(industrial_period="2026-02"),
            }
        )
    assert exc.value.errors()[0]["type"] == "value_error"
