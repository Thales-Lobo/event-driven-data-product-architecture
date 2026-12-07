"""The standards projections address every version by its period (ADR 0003, no I/O).

January and February each have a v1, so every identifier a projection emits for a
version, and every revision link, must stay within one period. Identity itself is
pinned in ``test_identity.py``; these tests check that the projections use it with the
right period.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from datamesh.adapters.standards import dcat, identity, openlineage, prov
from datamesh.adapters.standards.namespaces import PREFIXES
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
        version=2,
        value=249.68,
        created_at=AT,
        metadata=_product("2026-02"),
        triggered_by=I,
        trigger_version=2,
    )
    entity = _node(bundle, f"{BASE}/data-products/monthly_gdp/periods/2026-02/versions/2")
    assert entity["prov:wasDerivedFrom"] == [
        {"@id": identity.base_data_version_uri(BASE, I, "2026-02", 2)},
        {"@id": identity.base_data_version_uri(BASE, S, "2026-02", 1)},
    ]
    assert entity["prov:wasRevisionOf"] == {
        "@id": f"{BASE}/data-products/monthly_gdp/periods/2026-02/versions/1"
    }
    assert entity["prov:wasGeneratedBy"] == {
        "@id": f"{BASE}/runs/recalculation/monthly_gdp/2026-02/2"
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
        version=1,
        value=249.68,
        created_at=AT,
        metadata=_product("2026-02"),
    )
    entity = _node(
        bundle, identity.product_version_uri(BASE, "monthly_gdp", "2026-02", 1)
    )
    assert "prov:wasRevisionOf" not in entity


def test_a_dcat_revision_is_a_version_of_its_period() -> None:
    dataset = dcat.product_dataset(
        base=BASE,
        product_id="monthly_gdp",
        version=2,
        value=249.68,
        created_at=AT,
        metadata=_product("2026-02"),
    )
    gdp = f"{BASE}/data-products/monthly_gdp"
    assert dataset["@id"] == f"{gdp}/periods/2026-02/versions/2"
    assert dataset["dct:isVersionOf"] == {"@id": f"{gdp}/periods/2026-02"}
    assert dataset["dcat:previousVersion"] == {"@id": f"{gdp}/periods/2026-02/versions/1"}
    assert dataset["dct:temporal"]["skos:prefLabel"] == "2026-02"
    assert "dcat:inSeries" not in dataset  # the period is the series member


def test_a_dcat_first_revision_has_no_previous_version() -> None:
    dataset = dcat.base_data_dataset(
        base=BASE,
        base_data_id=I,
        version=1,
        value=121.7,
        reference_period="2026-02",
        created_at=AT,
        metadata=_base_data("2026-02"),
    )
    assert dataset["dct:isVersionOf"] == {"@id": f"{BASE}/base-data/{I}/periods/2026-02"}
    assert "dcat:previousVersion" not in dataset


# Ordered by period then revision, so a late correction of January sits before
# February although it was created after it.
VERSIONS: list[dict[str, Any]] = [
    {"reference_period": "2026-01", "version": 1, "created_at": AT},
    {"reference_period": "2026-01", "version": 2, "created_at": AT + timedelta(days=40)},
    {"reference_period": "2026-02", "version": 1, "created_at": AT + timedelta(days=30)},
]


def _span(document: dict[str, Any]) -> tuple[str, str]:
    return document["dct:issued"]["@value"], document["dct:modified"]["@value"]


def test_a_series_has_one_member_per_period_and_spans_every_revision() -> None:
    series = dcat.dataset_series(
        base=BASE, identifier=I, is_product=False, description="", versions=VERSIONS
    )
    january, february = (
        f"{BASE}/base-data/{I}/periods/{p}" for p in ("2026-01", "2026-02")
    )
    assert series["dcat:seriesMember"] == [{"@id": january}, {"@id": february}]
    assert (series["dcat:first"], series["dcat:last"]) == (
        {"@id": january},
        {"@id": february},
    )
    assert (series["edp:periodCount"], series["edp:versionCount"]) == (2, 3)
    assert _span(series) == (AT.isoformat(), (AT + timedelta(days=40)).isoformat())


def test_a_period_has_its_revisions_as_versions_and_the_last_as_current() -> None:
    january = [v for v in VERSIONS if v["reference_period"] == "2026-01"]
    period = dcat.period_dataset(
        base=BASE,
        identifier="monthly_gdp",
        is_product=True,
        reference_period="2026-01",
        description="",
        versions=january,
    )
    gdp = f"{BASE}/data-products/monthly_gdp"
    assert period["@id"] == f"{gdp}/periods/2026-01"
    assert period["dcat:inSeries"] == {"@id": gdp}
    assert period["dcat:hasVersion"] == [
        {"@id": f"{gdp}/periods/2026-01/versions/1"},
        {"@id": f"{gdp}/periods/2026-01/versions/2"},
    ]
    assert period["dcat:hasCurrentVersion"] == {
        "@id": f"{gdp}/periods/2026-01/versions/2"
    }
    assert period["dct:temporal"]["skos:prefLabel"] == "2026-01"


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


def test_openlineage_keeps_the_same_product_version_of_two_periods_apart() -> None:
    def recalculation(period: str) -> dict[str, Any]:
        return openlineage.product_run_event(
            event_type="COMPLETE",
            base=BASE,
            namespace="datamesh",
            product_id="monthly_gdp",
            reference_period=period,
            version=1,
            value=249.48,
            rule_id="calc_gdp_weighted_avg",
            rule_version="v2.1",
            owner_domain="economic_indicators",
            description="Monthly GDP.",
            lineage=_product(period).composition_lineage,
            triggered_by=I,
            occurred_at=AT,
        )

    january, february = recalculation("2026-01"), recalculation("2026-02")
    assert january["run"]["runId"] != february["run"]["runId"]
    versions = [
        event["outputs"][0]["facets"]["version"]["datasetVersion"]
        for event in (january, february)
    ]
    assert versions == ["2026-01/v1", "2026-02/v1"]


def _documents(base: str) -> list[dict[str, Any]]:
    """One document of each projection that mints identifiers, for one base URI."""
    product = _product("2026-01")
    return [
        dcat.base_data_dataset(
            base=base,
            base_data_id=I,
            version=2,
            value=113.0,
            reference_period="2026-01",
            created_at=AT,
            metadata=_base_data("2026-01"),
        ),
        dcat.product_dataset(
            base=base,
            product_id="monthly_gdp",
            version=2,
            value=249.68,
            created_at=AT,
            metadata=product,
        ),
        prov.base_data_provenance(
            base=base,
            base_data_id=I,
            version=2,
            value=113.0,
            created_at=AT,
            metadata=_base_data("2026-01"),
        ),
        prov.product_provenance(
            base=base,
            product_id="monthly_gdp",
            version=2,
            value=249.68,
            created_at=AT,
            metadata=product,
            triggered_by=I,
            trigger_version=2,
        ),
        openlineage.base_data_run_event(
            event_type="COMPLETE",
            base=base,
            namespace="datamesh",
            base_data_id=I,
            version=2,
            value=113.0,
            reference_period="2026-01",
            source_system="FIESP_Inbound_API",
            owner_domain="economic_indicators",
            description="Industrial production.",
            occurred_at=AT,
        ),
        openlineage.product_run_event(
            event_type="COMPLETE",
            base=base,
            namespace="datamesh",
            product_id="monthly_gdp",
            reference_period="2026-01",
            version=2,
            value=249.68,
            rule_id="calc_gdp_weighted_avg",
            rule_version="v2.1",
            owner_domain="economic_indicators",
            description="Monthly GDP.",
            lineage=product.composition_lineage,
            triggered_by=I,
            occurred_at=AT,
        ),
    ]


def test_a_trailing_slash_on_the_base_changes_no_published_identifier() -> None:
    # CATALOG_BASE_URI is configuration: "http://host/" and "http://host" are one
    # catalog, and every URI an auditor has cited must survive either spelling.
    assert _documents(f"{BASE}/") == _documents(BASE)


def test_the_catalog_is_one_dcat_catalog_with_its_api_and_every_series() -> None:
    # The document a harvester starts from: pinned whole, because every term in it is
    # what a harvester reads. The base carries a trailing slash, as configuration may.
    series = [{"@id": f"{BASE}/data-products/monthly_gdp"}]
    document = dcat.catalog(base=f"{BASE}/", publisher="IME-USP", series=series)

    assert document == {
        "@context": PREFIXES,
        "@id": f"{BASE}/catalog",
        "@type": "dcat:Catalog",
        "dct:title": "Event-Driven Data Product Platform Catalog",
        "dct:description": (
            "Base Data assets and Data Products published by the event-driven "
            "Data Mesh reference implementation."
        ),
        "dct:publisher": {
            "@id": f"{BASE}/agents/platform",
            "@type": "foaf:Agent",
            "foaf:name": "IME-USP",
        },
        "dct:conformsTo": {"@id": "http://www.w3.org/ns/dcat#"},
        "dcat:service": [
            {
                "@id": f"{BASE}/catalog#api",
                "@type": "dcat:DataService",
                "dct:title": "Catalog HTTP API",
                "dcat:endpointURL": {"@id": BASE},
                "dcat:endpointDescription": {"@id": f"{BASE}/openapi.json"},
            }
        ],
        "dcat:dataset": series,
    }
