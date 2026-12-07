"""The standards projections address a Base Data version by its period (ADR 0003, no I/O).

January and February each have a v1, so every identifier a projection emits for a Base
Data version, and every revision link, must stay within one period. Identity itself is
pinned in ``test_identity.py``; these tests check that the projections use it with the
right period.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from datamesh.adapters.standards import dcat, identity, openlineage, prov
from datamesh.domain.metadata import (
    BaseDataMetadata,
    BusinessMetadata,
    CompositionLineageEntry,
    DataProductMetadata,
    GovernanceMetadata,
    OperationalMetadata,
    Provenance,
    TechnicalMetadata,
)

BASE = "http://catalog.test"
AT = datetime(2026, 3, 1, 8, 0, tzinfo=UTC)
I = "base_industrial_production"  # noqa: E741 - the qualification's symbol
S = "base_services_revenue"


def _base_data(period: str) -> BaseDataMetadata:
    return BaseDataMetadata(
        technical=TechnicalMetadata(source_system="FIESP_Inbound_API"),
        operational=OperationalMetadata(),
        business=BusinessMetadata(
            domain="industry", description="Industrial production."
        ),
        governance=GovernanceMetadata(owner_domain="economic_indicators"),
        provenance=Provenance(
            extraction_timestamp=AT,
            reference_period=period,
            raw_data_pointer=f"https://mock-api.local/fiesp/industrial/{period}",
        ),
    )


def _product(period: str) -> DataProductMetadata:
    return DataProductMetadata(
        technical=TechnicalMetadata(source_system="internal_orchestrator"),
        operational=OperationalMetadata(),
        business=BusinessMetadata(domain="macro", description="Monthly GDP."),
        governance=GovernanceMetadata(owner_domain="economic_indicators"),
        reference_period=period,
        composition_lineage=[
            CompositionLineageEntry(
                base_data_id=I, reference_period=period, version=2, timestamp_used=AT
            ),
            CompositionLineageEntry(
                base_data_id=S, reference_period=period, version=1, timestamp_used=AT
            ),
        ],
        rule_id="calc_gdp_weighted_avg",
        rule_version="v2.1",
        triggered_by=I,
        triggered_by_version=2,
    )


def _node(bundle: dict[str, Any], uri: str) -> dict[str, Any]:
    nodes: list[dict[str, Any]] = [n for n in bundle["@graph"] if n["@id"] == uri]
    [node] = nodes
    return node


def test_a_base_data_revision_revises_the_same_period() -> None:
    bundle = prov.base_data_provenance(
        base=BASE,
        base_data_id=I,
        version=2,
        value=113.0,
        created_at=AT,
        metadata=_base_data("2026-02"),
    )
    entity = _node(bundle, identity.base_data_version_uri(BASE, I, "2026-02", 2))
    assert entity["prov:wasRevisionOf"] == {
        "@id": identity.base_data_version_uri(BASE, I, "2026-02", 1)
    }
    assert entity["prov:wasGeneratedBy"] == {
        "@id": identity.ingestion_run_uri(BASE, I, "2026-02", 2)
    }


def test_a_product_cites_each_input_and_its_trigger_in_the_products_period() -> None:
    bundle = prov.product_provenance(
        base=BASE,
        product_id="monthly_gdp",
        version=5,
        value=249.68,
        created_at=AT,
        metadata=_product("2026-02"),
        previous_version=3,
        triggered_by=I,
        trigger_version=2,
    )
    entity = _node(bundle, identity.product_version_uri(BASE, "monthly_gdp", 5))
    assert entity["prov:wasDerivedFrom"] == [
        {"@id": identity.base_data_version_uri(BASE, I, "2026-02", 2)},
        {"@id": identity.base_data_version_uri(BASE, S, "2026-02", 1)},
    ]
    # The revised version is the caller's lookup within the period, never version - 1.
    assert entity["prov:wasRevisionOf"] == {
        "@id": identity.product_version_uri(BASE, "monthly_gdp", 3)
    }
    # Pinned literally: January's and February's v2 events are different messages.
    event_uri = f"{BASE}/events/base_data.updated/{I}/2026-02/2"
    assert _node(bundle, event_uri)["prov:wasDerivedFrom"] == {
        "@id": identity.base_data_version_uri(BASE, I, "2026-02", 2)
    }


def test_a_products_first_version_of_a_period_revises_nothing() -> None:
    bundle = prov.product_provenance(
        base=BASE,
        product_id="monthly_gdp",
        version=4,
        value=249.68,
        created_at=AT,
        metadata=_product("2026-02"),
    )
    entity = _node(bundle, identity.product_version_uri(BASE, "monthly_gdp", 4))
    assert "prov:wasRevisionOf" not in entity


def test_a_series_current_version_is_its_last_member_and_its_dates_span_all() -> None:
    # Members are ordered by period then revision, so a late correction of January
    # sits before February although it was created after it.
    members: list[dict[str, Any]] = [
        {"reference_period": "2026-01", "version": 1, "created_at": AT},
        {
            "reference_period": "2026-01",
            "version": 2,
            "created_at": AT + timedelta(days=40),
        },
        {
            "reference_period": "2026-02",
            "version": 1,
            "created_at": AT + timedelta(days=30),
        },
    ]
    series = dcat.dataset_series(
        base=BASE, identifier=I, is_product=False, description="", versions=members
    )
    assert series["dcat:seriesMember"] == [
        {
            "@id": identity.base_data_version_uri(
                BASE, I, m["reference_period"], m["version"]
            )
        }
        for m in members
    ]
    assert series["dcat:hasCurrentVersion"] == {
        "@id": identity.base_data_version_uri(BASE, I, "2026-02", 1)
    }
    assert (series["dct:issued"]["@value"], series["dct:modified"]["@value"]) == (
        AT.isoformat(),
        (AT + timedelta(days=40)).isoformat(),
    )


def test_openlineage_keeps_the_same_revision_of_two_periods_apart() -> None:
    def ingestion(period: str) -> dict[str, Any]:
        return openlineage.base_data_run_event(
            event_type="COMPLETE",
            base=BASE,
            namespace="datamesh",
            base_data_id=I,
            version=1,
            value=112.5,
            reference_period=period,
            source_system="FIESP_Inbound_API",
            owner_domain="economic_indicators",
            description="Industrial production.",
            occurred_at=AT,
        )

    january, february = ingestion("2026-01"), ingestion("2026-02")
    assert january["run"]["runId"] != february["run"]["runId"]
    versions = [
        event["outputs"][0]["facets"]["version"]["datasetVersion"]
        for event in (january, february)
    ]
    assert versions == ["2026-01/v1", "2026-02/v1"]
