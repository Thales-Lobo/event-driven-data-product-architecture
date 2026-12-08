"""Control-plane event contracts: what travels on Kafka must survive the trip (no I/O)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from datamesh.domain.events import BaseDataUpdatedEvent, DataProductRecalculatedEvent

AT = datetime(2026, 3, 1, 8, 0, tzinfo=UTC)


def base_data_updated() -> BaseDataUpdatedEvent:
    return BaseDataUpdatedEvent(
        base_data_id="base_industrial_production",
        reference_period="2026-02",
        version=1,
        occurred_at=AT,
    )


def product_recalculated() -> DataProductRecalculatedEvent:
    return DataProductRecalculatedEvent(
        product_id="monthly_gdp",
        reference_period="2026-01",
        version=2,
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


@pytest.mark.parametrize(
    ("event", "key"),
    [
        (base_data_updated(), "base_data_id"),
        (product_recalculated(), "product_id"),
    ],
)
def test_an_event_names_a_version_and_when_it_was_written(
    event: BaseDataUpdatedEvent | DataProductRecalculatedEvent, key: str
) -> None:
    # §4.6: the event carries the resource's id and the new version's timestamp. The
    # value and the lineage stay in the version, their one source; a copy in the event
    # would be a second serialization a consumer could trust instead.
    assert set(event.model_dump()) == {
        "event_type",
        key,
        "reference_period",
        "version",
        "occurred_at",
    }


def test_an_event_cannot_claim_another_type() -> None:
    wire = (
        base_data_updated()
        .model_dump_json()
        .replace("base_data.updated", "data_product.recalculated")
    )
    with pytest.raises(ValidationError) as exc:
        BaseDataUpdatedEvent.model_validate_json(wire)
    assert exc.value.errors()[0]["type"] == "literal_error"


@pytest.mark.parametrize("extra", ['"value":121.7', '"composition_lineage":[]'])
def test_an_event_with_an_undeclared_field_is_rejected(extra: str) -> None:
    # An event written before the events were thinned is rejected, not half-read.
    wire = base_data_updated().model_dump_json()[:-1] + f",{extra}}}"
    with pytest.raises(ValidationError) as exc:
        BaseDataUpdatedEvent.model_validate_json(wire)
    assert exc.value.errors()[0]["type"] == "extra_forbidden"
