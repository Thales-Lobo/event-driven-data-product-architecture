"""The standards projections address every version by its period (ADR 0003, no I/O).

January and February each have a v1, so every identifier a projection emits for a
version, and every revision link, must stay within one period. Identity itself is
pinned in ``test_identity.py``; these tests check that the projections use it with the
right period.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from functools import cache
from pathlib import Path
from typing import Any, get_args

import pytest
from rdflib import RDF, Graph, Literal, URIRef
from rdflib.namespace import XSD
from rdflib.query import ResultRow

from datamesh.adapters.standards import datacube, dcat, identity, openlineage, prov
from datamesh.adapters.standards.json_schema import SCHEMAS
from datamesh.adapters.standards.namespaces import (
    EDP,
    EDP_CLASSES,
    EDP_INDIVIDUALS,
    EDP_PROPERTIES,
    EU_FREQUENCY,
    FREQUENCY_MAP,
    LAW_MAP,
    PREFIXES,
    PROV,
    SCHEMA,
    json_ld_context,
)
from datamesh.adapters.standards.schema_rules import KEYWORD
from datamesh.domain.metadata import (
    ApplicableLaw,
    BaseDataMetadata,
    BusinessMetadata,
    CompositionLineageEntry,
    DataProductMetadata,
    GovernanceMetadata,
    LawNotInherited,
    OperationalMetadata,
    Provenance,
    SensitivityLevel,
    TechnicalMetadata,
    UpdateFrequency,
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
        governance=GovernanceMetadata(
            owner_domain="economic_indicators", applicable_laws=["not_applicable"]
        ),
        provenance=Provenance(
            extraction_timestamp=AT,
            reference_period=period,
            raw_data_pointer=f"https://mock-api.local/fiesp/industrial/{period}",
        ),
    )


REASON = "No person can be identified from the output."


def _product(period: str) -> DataProductMetadata:
    return DataProductMetadata(
        technical=TechnicalMetadata(source_system="internal_orchestrator"),
        operational=OperationalMetadata(),
        business=BusinessMetadata(domain="macro", description="Monthly GDP."),
        governance=GovernanceMetadata(
            owner_domain="economic_indicators", applicable_laws=["not_applicable"]
        ),
        reference_period=period,
        composition_lineage=[
            CompositionLineageEntry(
                base_data_id=I,
                reference_period=period,
                version=2,
                timestamp_used=AT,
                applicable_laws=["not_applicable"],
            ),
            CompositionLineageEntry(
                base_data_id=S,
                reference_period=period,
                version=1,
                timestamp_used=AT,
                applicable_laws=["lgpd"],
            ),
        ],
        laws_not_inherited=[LawNotInherited(law="lgpd", reason=REASON)],
        rule_id="calc_gdp_weighted_avg",
        rule_version="v2.1",
        triggered_by=I,
        triggered_by_version=2,
    )


def _measurement(dataset: dict[str, Any], metric: str) -> dict[str, Any] | None:
    """The dataset's DQV measurement of one metric, if it has one."""
    measurements: list[dict[str, Any]] = dataset.get("dqv:hasQualityMeasurement", [])
    found = [m for m in measurements if m["dqv:isMeasurementOf"]["@id"] == metric]
    assert len(found) <= 1
    return found[0] if found else None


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
    run_uri = f"{BASE}/runs/recalculation/monthly_gdp/2026-02/2"
    assert entity["prov:wasGeneratedBy"] == {"@id": run_uri}
    # Pinned literally: January's and February's v2 events are different messages.
    event_uri = f"{BASE}/events/base_data.updated/{I}/2026-02/2"
    run = _node(bundle, run_uri)
    assert run["prov:wasStartedBy"] == {"@id": event_uri}
    event = _node(bundle, event_uri)
    assert event["prov:wasDerivedFrom"] == {
        "@id": identity.base_data_version_uri(BASE, I, "2026-02", 2)
    }
    assert event["dct:type"] == "base_data.updated"  # the topic, which names the event
    # Each input is cited at the exact version used, in the run and as an entity.
    assert event["dcat:version"] == "2"
    assert [u["dcat:version"] for u in run["prov:qualifiedUsage"]] == ["2", "1"]
    inputs = [
        _node(bundle, identity.base_data_version_uri(BASE, b, "2026-02", v))
        for b, v in ((I, 2), (S, 1))
    ]
    assert [node["dcat:version"] for node in inputs] == ["2", "1"]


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


def test_the_current_version_and_the_last_period_are_the_latest_of_three() -> None:
    # Three of each: with two, the second element and the last are the same one.
    versions = [
        {"reference_period": p, "version": v, "created_at": AT}
        for p in ("2026-01", "2026-02", "2026-03")
        for v in (1, 2, 3)
    ]
    common: dict[str, Any] = {
        "base": BASE,
        "identifier": I,
        "is_product": False,
        "description": "",
    }
    series = dcat.dataset_series(**common, versions=versions)
    march = [v for v in versions if v["reference_period"] == "2026-03"]
    period = dcat.period_dataset(**common, reference_period="2026-03", versions=march)
    uri = f"{BASE}/base-data/{I}/periods/2026-03"
    assert series["dcat:last"] == {"@id": uri}
    assert period["dcat:hasCurrentVersion"] == {"@id": f"{uri}/versions/3"}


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


def _linked_data(base: str) -> list[dict[str, Any]]:
    """One JSON-LD document of each kind the catalog publishes, as its routes do."""
    product = _product("2026-01")
    # Every optional list and score filled in, so each term that carries one is published:
    # dcat:keyword, dpv:hasApplicableLaw and the DQV measurement.
    measured = product.model_copy(
        update={
            "operational": OperationalMetadata(data_quality_score=98.5, last_refresh=AT),
            "business": BusinessMetadata(
                domain="macro", description="Monthly GDP.", semantic_tags=["gdp"]
            ),
            "governance": GovernanceMetadata(
                owner_domain="economic_indicators", applicable_laws=["lgpd"]
            ),
        }
    )
    return [
        dcat.catalog(
            base=base,
            publisher="IME-USP",
            series=[{"@id": identity.product_series_uri(base, "monthly_gdp")}],
        ),
        dcat.dataset_series(
            base=base,
            identifier=I,
            is_product=False,
            description="Industrial production.",
            versions=VERSIONS,
        ),
        dcat.period_dataset(
            base=base,
            identifier="monthly_gdp",
            is_product=True,
            reference_period="2026-01",
            description="Monthly GDP.",
            versions=VERSIONS[:2],
        ),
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
            metadata=measured,
            dependencies=[I, S],
            inputs=[OperationalMetadata(update_frequency="monthly", last_refresh=AT)],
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
        # The route wraps the plan in the full context (/data-products/{id}/definition).
        {
            "@context": json_ld_context(base),
            **prov.plan(
                base=base,
                rule_id="calc_gdp_weighted_avg",
                rule_version="v2.1",
                product_id="monthly_gdp",
                dependencies=[I, S],
            ),
        },
        dcat.schema_org_dataset(
            base=base,
            identifier="monthly_gdp",
            is_product=True,
            version=2,
            value=249.68,
            created_at=AT,
            description="Monthly GDP.",
            keywords=["gdp"],
            owner_domain="economic_indicators",
            sensitivity_level="internal",
            reference_period="2026-01",
            derived_from=[identity.base_data_version_uri(base, I, "2026-01", 2)],
        ),
        # A product's series, which distributes its cube, and the cube (ADR 0009).
        dcat.dataset_series(
            base=base,
            identifier="monthly_gdp",
            is_product=True,
            description="Monthly GDP.",
            versions=VERSIONS,
        ),
        datacube.data_set(
            base=base,
            product_id="monthly_gdp",
            owner_domain="economic_indicators",
            versions=[{**v, "value": 249.0 + v["version"]} for v in VERSIONS],
        ),
        # ?profile=jsonld: the native payload, annotated.
        dcat.annotate(
            {
                "product_id": "monthly_gdp",
                "reference_period": "2026-01",
                "version": 2,
                "value": 249.68,
                "metadata": product.model_dump(mode="json"),
                "composition_lineage": [
                    entry.model_dump(mode="json") for entry in product.composition_lineage
                ],
                "created_at": AT.isoformat(),
            },
            base=base,
            resource_uri=identity.product_version_uri(base, "monthly_gdp", "2026-01", 2),
            types=["dcat:Dataset", "prov:Entity"],
        ),
    ]


def _documents(base: str) -> list[dict[str, Any]]:
    """One document of each projection that mints identifiers, for one base URI."""
    product = _product("2026-01")
    return [
        *_linked_data(base),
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


def test_a_quality_score_is_published_as_a_dqv_measurement_and_its_absence_as_none() -> (
    None
):
    scored = _base_data("2026-01").model_copy(
        update={"operational": OperationalMetadata(data_quality_score=87.5)}
    )
    common: dict[str, Any] = {
        "base": BASE,
        "base_data_id": I,
        "version": 1,
        "value": 112.5,
        "reference_period": "2026-01",
        "created_at": AT,
    }
    dataset = dcat.base_data_dataset(**common, metadata=scored)
    unscored = dcat.base_data_dataset(**common, metadata=_base_data("2026-01"))

    assert _measurement(dataset, "edp:dataQualityScoreMetric") == {
        "@type": "dqv:QualityMeasurement",
        "dqv:isMeasurementOf": {
            "@id": "edp:dataQualityScoreMetric",
            "@type": "dqv:Metric",
            "skos:prefLabel": "Platform data quality score (0-100)",
        },
        "dqv:value": 87.5,
        "edp:qualityStatus": "pending",
    }
    # No score is no measurement, never a measurement of nothing.
    assert _measurement(unscored, "edp:dataQualityScoreMetric") is None


def test_a_base_datas_first_version_of_a_period_revises_nothing() -> None:
    bundle = prov.base_data_provenance(
        base=BASE,
        base_data_id=I,
        version=1,
        value=112.5,
        created_at=AT,
        metadata=_base_data("2026-02"),
    )
    entity = _node(bundle, identity.base_data_version_uri(BASE, I, "2026-02", 1))
    assert "prov:wasRevisionOf" not in entity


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


def test_schema_org_publishes_a_reading_as_a_dataset_search_engines_index() -> None:
    uri = f"{BASE}/data-products/monthly_gdp/periods/2026-01/versions/2"
    inputs = [identity.base_data_version_uri(BASE, I, "2026-01", 2)]
    common: dict[str, Any] = {
        "base": BASE,
        "identifier": "monthly_gdp",
        "is_product": True,
        "version": 2,
        "value": 249.68,
        "created_at": AT,
        "description": "Monthly GDP.",
        "keywords": ["gdp"],
        "owner_domain": "macro",
        "reference_period": "2026-01",
    }
    internal = dcat.schema_org_dataset(
        **common, sensitivity_level="internal", derived_from=inputs
    )
    public = dcat.schema_org_dataset(**common, sensitivity_level="public")

    assert internal == {
        "@context": "https://schema.org/",
        "@type": "Dataset",
        "@id": uri,
        "name": "monthly_gdp 2026-01 (v2)",
        "identifier": "monthly_gdp",
        "description": "Monthly GDP.",
        "version": "2",
        "keywords": ["gdp"],
        "datePublished": "2026-03-01T08:00:00+00:00",
        "dateModified": "2026-03-01T08:00:00+00:00",
        "isAccessibleForFree": False,
        "creator": {"@type": "Organization", "name": "macro"},
        "publisher": {"@type": "Organization", "name": "macro"},
        "variableMeasured": {
            "@type": "PropertyValue",
            "name": "monthly_gdp",
            "value": 249.68,
        },
        "distribution": {
            "@type": "DataDownload",
            "encodingFormat": "application/json",
            "contentUrl": uri,
        },
        "temporalCoverage": "2026-01",
        "isBasedOn": [{"@type": "Dataset", "@id": inputs[0]}],
    }
    # Only a public reading is free to access, and no lineage is no isBasedOn.
    assert public["isAccessibleForFree"] is True
    assert "isBasedOn" not in public


@pytest.mark.parametrize(
    ("level", "right"),
    [
        (SensitivityLevel.PUBLIC, "PUBLIC"),
        (SensitivityLevel.INTERNAL, "NON_PUBLIC"),
        (SensitivityLevel.RESTRICTED, "NON_PUBLIC"),
    ],
)
def test_a_dataset_states_its_sensitivity_as_an_eu_access_right(
    level: SensitivityLevel, right: str
) -> None:
    # The catalog lists a restricted asset and says it is restricted (D-024): the
    # statement is this term, from the EU Access Right authority table.
    metadata = _base_data("2026-01").model_copy(
        update={
            "governance": GovernanceMetadata(
                owner_domain="economic_indicators",
                sensitivity_level=level,
                applicable_laws=["not_applicable"],
            )
        }
    )
    dataset = dcat.base_data_dataset(
        base=BASE,
        base_data_id=I,
        version=1,
        value=112.5,
        reference_period="2026-01",
        created_at=AT,
        metadata=metadata,
    )
    assert dataset["dct:accessRights"] == {
        "@id": f"http://publications.europa.eu/resource/authority/access-right/{right}"
    }


def test_a_datasets_access_control_is_an_odrl_permission_to_read_it() -> None:
    dataset = dcat.base_data_dataset(
        base=BASE,
        base_data_id=I,
        version=1,
        value=112.5,
        reference_period="2026-01",
        created_at=AT,
        metadata=_base_data("2026-01"),
    )
    [permission] = dataset["odrl:hasPolicy"]["odrl:permission"]
    assert permission["odrl:action"] == {"@id": "odrl:read"}
    assert permission["odrl:target"] == {"@id": dataset["@id"]}


def test_a_dcat_dataset_names_its_run_inputs_agent_and_times_in_prov() -> None:
    product = dcat.product_dataset(
        base=BASE,
        product_id="monthly_gdp",
        version=2,
        value=249.68,
        created_at=AT,
        metadata=_product("2026-01"),
    )
    reading = dcat.base_data_dataset(
        base=BASE,
        base_data_id=I,
        version=2,
        value=113.0,
        reference_period="2026-01",
        created_at=AT + timedelta(hours=1),
        metadata=_base_data("2026-01"),
    )

    # The harvester's view of lineage: the same input versions PROV-O cites.
    assert product["prov:wasDerivedFrom"] == [
        {"@id": f"{BASE}/base-data/{I}/periods/2026-01/versions/2"},
        {"@id": f"{BASE}/base-data/{S}/periods/2026-01/versions/1"},
    ]
    assert product["dct:source"] == product["prov:wasDerivedFrom"]
    assert product["prov:wasGeneratedBy"] == {
        "@id": f"{BASE}/runs/recalculation/monthly_gdp/2026-01/2"
    }
    assert product["prov:wasAttributedTo"] == {"@id": f"{BASE}/agents/orchestrator"}
    assert reading["prov:wasGeneratedBy"] == {
        "@id": f"{BASE}/runs/ingestion/{I}/2026-01/2"
    }
    assert reading["prov:wasAttributedTo"] == {
        "@id": f"{BASE}/agents/source/FIESP_Inbound_API"
    }
    assert reading["prov:atLocation"] == {
        "@id": "https://mock-api.local/fiesp/industrial/2026-01"
    }
    # A reading was generated when the source was read, not when the platform stored
    # it an hour later.
    assert [d["prov:generatedAtTime"] for d in (product, reading)] == [
        {"@type": "xsd:dateTime", "@value": AT.isoformat()}
    ] * 2
    assert [d["dcat:version"] for d in (product, reading)] == ["2", "2"]
    [distribution] = reading["dcat:distribution"]
    assert distribution["dcat:mediaType"] == {
        "@id": "https://www.iana.org/assignments/media-types/application/json"
    }


def test_a_run_follows_its_versioned_rule_and_a_reading_credits_its_source() -> None:
    plan = {"@id": f"{BASE}/plans/calc_gdp_weighted_avg/v2.1"}
    product = prov.product_provenance(
        base=BASE,
        product_id="monthly_gdp",
        version=2,
        value=249.68,
        created_at=AT,
        metadata=_product("2026-01"),
    )
    run = _node(product, f"{BASE}/runs/recalculation/monthly_gdp/2026-01/2")
    entity = _node(
        product, f"{BASE}/data-products/monthly_gdp/periods/2026-01/versions/2"
    )
    orchestrator = {"@id": f"{BASE}/agents/orchestrator"}
    assert run["prov:qualifiedAssociation"]["prov:hadPlan"] == plan
    assert run["prov:qualifiedAssociation"]["prov:agent"] == orchestrator
    assert [d["prov:hadPlan"] for d in entity["prov:qualifiedDerivation"]] == [plan, plan]
    assert (entity["prov:wasAttributedTo"], entity["dcat:version"]) == (orchestrator, "2")
    assert _node(product, orchestrator["@id"])["@type"] == [
        "prov:SoftwareAgent",
        "prov:Agent",
    ]

    reading = prov.base_data_provenance(
        base=BASE,
        base_data_id=I,
        version=1,
        value=112.5,
        created_at=AT + timedelta(hours=1),
        metadata=_base_data("2026-01"),
    )
    # The external source is credited with the reading, as an Agent the platform does
    # not control, never as one of its own SoftwareAgents.
    source = f"{BASE}/agents/source/FIESP_Inbound_API"
    uri = f"{BASE}/base-data/{I}/periods/2026-01/versions/1"
    entity = _node(reading, uri)
    assert (entity["prov:wasAttributedTo"], entity["dcat:version"]) == (
        {"@id": source},
        "1",
    )
    assert _node(reading, source)["@type"] == ["prov:Agent", "prov:Organization"]
    # The run is the platform's own: from reading the source to committing the version.
    service = f"{BASE}/agents/ingestion-service"
    run = _node(reading, f"{BASE}/runs/ingestion/{I}/2026-01/1")
    assert run["prov:wasAssociatedWith"] == {"@id": service}
    assert run["prov:generated"] == {"@id": uri}
    assert (run["prov:startedAtTime"]["@value"], run["prov:endedAtTime"]["@value"]) == (
        AT.isoformat(),
        (AT + timedelta(hours=1)).isoformat(),
    )
    assert _node(reading, service)["@type"] == ["prov:SoftwareAgent", "prov:Agent"]


def test_a_plan_is_the_versioned_rule_with_a_port_per_input_and_one_for_its_product() -> (
    None
):
    document = prov.plan(
        base=BASE,
        rule_id="calc_gdp_weighted_avg",
        rule_version="v2.1",
        product_id="monthly_gdp",
        dependencies=[I, S],
    )
    plan = f"{BASE}/plans/calc_gdp_weighted_avg/v2.1"
    assert (document["@id"], document["dcat:version"]) == (plan, "v2.1")
    assert document["edp:appliesToProduct"] == {
        "@id": f"{BASE}/data-products/monthly_gdp"
    }
    assert [port["@id"] for port in document["provone:hasInPort"]] == [
        f"{plan}/ports/{I}",
        f"{plan}/ports/{S}",
    ]
    assert [port["@id"] for port in document["provone:hasOutPort"]] == [
        f"{plan}/ports/monthly_gdp"
    ]


@pytest.mark.parametrize(
    ("laws", "published"),
    [
        (["lgpd"], ["urn:lex:br:federal:lei:2018-08-14;13709"]),
        (["not_applicable"], ["https://w3id.org/dpv#NotApplicable"]),
    ],
)
def test_a_dataset_states_the_laws_that_apply_to_it_in_dpv(
    laws: list[ApplicableLaw], published: list[str]
) -> None:
    # ADR 0010: which laws bind the version, never a claim that they are met; the LGPD
    # by its LexML URN, and "none" as DPV's own NotApplicable.
    metadata = _base_data("2026-01").model_copy(
        update={
            "governance": GovernanceMetadata(
                owner_domain="economic_indicators", applicable_laws=laws
            )
        }
    )
    dataset = dcat.base_data_dataset(
        base=BASE,
        base_data_id=I,
        version=1,
        value=112.5,
        reference_period="2026-01",
        created_at=AT,
        metadata=metadata,
    )
    assert dataset["dpv:hasApplicableLaw"] == [{"@id": iri} for iri in published]


def _dpv_statements(document: dict[str, Any]) -> list[tuple[str, str]]:
    """What a product's document says about a law that stops at it: (law, reason)."""
    found = Graph().parse(data=json.dumps(document), format="json-ld")
    return [
        (str(row.law), str(row.reason))
        for row in found.query(
            """
            PREFIX dpv: <https://w3id.org/dpv#>
            PREFIX dct: <http://purl.org/dc/terms/>
            SELECT ?law ?reason WHERE {
              ?product dpv:hasApplicableLaw dpv:NotApplicable ;
                       dpv:hasApplicability ?stop .
              ?stop a dpv:NotApplicable ;
                    dct:subject ?law ;
                    dpv:hasJustification [ a dpv:Justification ;
                                           dct:description ?reason ] .
            }
            """
        )
        if isinstance(row, ResultRow)
    ]


def _dcat_product(metadata: DataProductMetadata) -> dict[str, Any]:
    return dcat.product_dataset(
        base=BASE,
        product_id="monthly_gdp",
        version=2,
        value=249.68,
        created_at=AT,
        metadata=metadata,
    )


@pytest.mark.filterwarnings("ignore:ConjunctiveGraph is deprecated:DeprecationWarning")
def test_a_product_states_which_inherited_law_stops_at_it_and_why() -> None:
    # ADR 0011, decision 9. A harvester that follows the lineage to an input under the
    # LGPD finds here why the product is not, as one question to the published RDF.
    document = _dcat_product(_product("2026-01"))
    assert _dpv_statements(document) == [
        ("urn:lex:br:federal:lei:2018-08-14;13709", REASON)
    ]


def test_a_product_that_drops_no_law_publishes_no_such_statement() -> None:
    inherits = _product("2026-01").model_copy(update={"laws_not_inherited": []})
    assert "dpv:hasApplicability" not in _dcat_product(inherits)


def test_every_applicable_law_the_domain_allows_has_one_published_iri() -> None:
    # One source (ADR 0010, decision 5): a code added to the domain and not the map
    # would be published as nothing, or the reverse as a law no version can declare.
    assert set(get_args(ApplicableLaw)) == set(LAW_MAP)
    assert len(set(LAW_MAP.values())) == len(LAW_MAP)


def test_every_update_frequency_the_domain_allows_has_one_published_concept() -> None:
    # The domain's closed set and the projection's map are one vocabulary: a value added
    # to one and not the other would be published as a term nobody defined.
    assert set(get_args(UpdateFrequency)) == set(FREQUENCY_MAP)
    assert all(concept.startswith(EU_FREQUENCY) for concept in FREQUENCY_MAP.values())
    assert {concept.removeprefix(EU_FREQUENCY) for concept in FREQUENCY_MAP.values()} == {
        "AS_NEEDED",
        "CONT",
        "DAILY",
        "WEEKLY",
        "MONTHLY",
        "QUARTERLY",
        "ANNUAL",
        "IRREG",
    }


@pytest.mark.parametrize(
    ("frequency", "published"),
    [
        ("monthly", "http://publications.europa.eu/resource/authority/frequency/MONTHLY"),
        # The table's "as needed": updated as deemed necessary, not on a schedule.
        (
            "on_demand",
            "http://publications.europa.eu/resource/authority/frequency/AS_NEEDED",
        ),
    ],
)
def test_a_dataset_states_how_often_it_is_refreshed_and_when_it_last_was(
    frequency: UpdateFrequency, published: str
) -> None:
    refreshed = AT + timedelta(days=1)
    metadata = _base_data("2026-01")
    metadata = metadata.model_copy(
        update={
            "operational": OperationalMetadata(
                update_frequency=frequency, last_refresh=refreshed
            )
        }
    )
    dataset = dcat.base_data_dataset(
        base=BASE,
        base_data_id=I,
        version=1,
        value=112.5,
        reference_period="2026-01",
        created_at=AT,
        metadata=metadata,
    )
    assert dataset["dct:accrualPeriodicity"] == {"@id": published}
    assert dataset["dct:modified"] == {
        "@type": "xsd:dateTime",
        "@value": refreshed.isoformat(),
    }


# --- The DCAT 3 profile's descriptors (ADR 0007, decision 6) -----------------------


def _reading(operational: OperationalMetadata) -> dict[str, Any]:
    """A Base Data version under this operational metadata, as DCAT."""
    metadata = _base_data("2026-01").model_copy(update={"operational": operational})
    return dcat.base_data_dataset(
        base=BASE,
        base_data_id=I,
        version=1,
        value=112.5,
        reference_period="2026-01",
        created_at=AT,
        metadata=metadata,
    )


def _gdp(
    refreshed: datetime,
    inputs: list[OperationalMetadata],
    dependencies: list[str] | None = None,
) -> dict[str, Any]:
    """A product version refreshed at ``refreshed``, from inputs with this metadata."""
    metadata = _product("2026-01").model_copy(
        update={"operational": OperationalMetadata(last_refresh=refreshed)}
    )
    return dcat.product_dataset(
        base=BASE,
        product_id="monthly_gdp",
        version=1,
        value=249.68,
        created_at=refreshed,
        metadata=metadata,
        dependencies=dependencies,
        inputs=inputs,
    )


@pytest.mark.parametrize(
    ("frequency", "refreshed", "end"),
    [
        ("daily", datetime(2026, 1, 31, 8, tzinfo=UTC), "2026-02-01T08:00:00+00:00"),
        ("weekly", datetime(2026, 12, 28, 8, tzinfo=UTC), "2027-01-04T08:00:00+00:00"),
        # Calendar months: the same day, or the month's last when it has no such day.
        ("monthly", datetime(2026, 1, 31, 8, tzinfo=UTC), "2026-02-28T08:00:00+00:00"),
        ("quarterly", datetime(2026, 11, 30, 8, tzinfo=UTC), "2027-02-28T08:00:00+00:00"),
        ("annual", datetime(2028, 2, 29, 8, tzinfo=UTC), "2029-02-28T08:00:00+00:00"),
        # No period: current until replaced, so the end is missing, as DCMI allows.
        ("on_demand", datetime(2026, 1, 31, 8, tzinfo=UTC), ""),
        ("continuous", datetime(2026, 1, 31, 8, tzinfo=UTC), ""),
        ("irregular", datetime(2026, 1, 31, 8, tzinfo=UTC), ""),
    ],
)
def test_a_version_is_valid_from_its_refresh_for_one_update_period(
    frequency: UpdateFrequency, refreshed: datetime, end: str
) -> None:
    operational = OperationalMetadata(update_frequency=frequency, last_refresh=refreshed)
    assert _reading(operational)["dct:valid"] == f"{refreshed.isoformat()}/{end}"


def test_a_version_never_refreshed_states_no_validity() -> None:
    assert "dct:valid" not in _reading(OperationalMetadata(update_frequency="monthly"))


def test_a_product_is_valid_only_while_every_input_is() -> None:
    computed = datetime(2026, 3, 10, 9, tzinfo=UTC)
    inputs = [
        OperationalMetadata(update_frequency="monthly", last_refresh=AT),
        OperationalMetadata(
            update_frequency="quarterly", last_refresh=datetime(2026, 3, 2, tzinfo=UTC)
        ),
        # An input with no period does not bound the product.
        OperationalMetadata(update_frequency="on_demand", last_refresh=AT),
    ]
    assert _gdp(computed, inputs)["dct:valid"] == (
        "2026-03-10T09:00:00+00:00/2026-04-01T08:00:00+00:00"
    )


def test_a_product_computed_from_an_input_already_out_of_date_was_never_current() -> None:
    computed = datetime(2026, 5, 1, tzinfo=UTC)
    stale = OperationalMetadata(update_frequency="monthly", last_refresh=AT)
    assert _gdp(computed, [stale])["dct:valid"] == f"{computed.isoformat()}/" + (
        computed.isoformat()
    )


def test_a_product_with_no_bounded_input_is_valid_until_replaced() -> None:
    unbounded = OperationalMetadata(update_frequency="irregular", last_refresh=AT)
    assert _gdp(AT, [unbounded, unbounded])["dct:valid"] == f"{AT.isoformat()}/"


def test_completeness_is_a_dqv_measurement_in_the_ldqd_completeness_dimension() -> None:
    assert _measurement(_reading(OperationalMetadata()), "edp:completenessMetric") == {
        "@type": "dqv:QualityMeasurement",
        "dqv:isMeasurementOf": {
            "@id": "edp:completenessMetric",
            "@type": "dqv:Metric",
            "dqv:inDimension": {"@id": "http://www.w3.org/2016/05/ldqd#completeness"},
        },
        "dqv:value": 1.0,
    }


@pytest.mark.parametrize(
    ("dependencies", "share"),
    [
        ([I, S], 1.0),
        # A definition that requires more than the lineage covers: the share is measured,
        # not assumed. The orchestrator never writes such a version (it skips it), so
        # this is what a consumer would see if it ever did.
        ([I, S, "base_retail_sales", "base_exports"], 0.5),
        # No definition, nothing to measure against: no measurement, not a guess.
        (None, None),
    ],
)
def test_a_products_completeness_is_the_share_of_its_dependencies_its_lineage_covers(
    dependencies: list[str] | None, share: float | None
) -> None:
    measurement = _measurement(_gdp(AT, [], dependencies), "edp:completenessMetric")
    assert (measurement and measurement["dqv:value"]) == share


def test_the_policy_is_named_by_a_dcmi_term_not_by_the_platforms_own() -> None:
    policy = _reading(OperationalMetadata())["odrl:hasPolicy"]
    assert (
        policy["dct:identifier"]
        == GovernanceMetadata(
            owner_domain="x", applicable_laws=["not_applicable"]
        ).access_control
    )
    assert not [key for key in policy if key.startswith("edp:")]


def test_a_document_served_alone_carries_its_context_and_an_embedded_one_does_not() -> (
    None
):
    reading: dict[str, Any] = {
        "base": BASE,
        "base_data_id": I,
        "version": 1,
        "value": 112.5,
        "reference_period": "2026-01",
        "created_at": AT,
        "metadata": _base_data("2026-01"),
    }
    product: dict[str, Any] = {
        "base": BASE,
        "product_id": "monthly_gdp",
        "version": 1,
        "value": 249.48,
        "created_at": AT,
        "metadata": _product("2026-01"),
    }
    january = [v for v in VERSIONS if v["reference_period"] == "2026-01"]
    period: dict[str, Any] = {
        "base": BASE,
        "identifier": I,
        "is_product": False,
        "reference_period": "2026-01",
        "description": "",
        "versions": january,
    }
    series: dict[str, Any] = {
        "base": BASE,
        "identifier": I,
        "is_product": False,
        "description": "",
        "versions": VERSIONS,
    }
    alone = [
        dcat.base_data_dataset(**reading),
        dcat.product_dataset(**product),
        dcat.period_dataset(**period),
        dcat.dataset_series(**series),
    ]
    embedded = [
        dcat.base_data_dataset(**reading, embed_context=False),
        dcat.product_dataset(**product, embed_context=False),
        dcat.period_dataset(**period, embed_context=False),
        dcat.dataset_series(**series, embed_context=False),
    ]
    assert [document.get("@context") for document in alone] == [PREFIXES] * 4
    assert ["@context" in document for document in embedded] == [False] * 4


# --- Every term published is a term of its vocabulary (#123) --------------------------
#
# The tests above check what the projections claim: which version a link names, and which
# period it stays in. These check the vocabulary the claims are written in, for every kind
# of document at once: a misspelled term, or one the vocabulary never defined, is
# otherwise valid JSON-LD that a harvester reads as a fact nobody can interpret.

VOCABULARIES = Path(__file__).parent / "vocabularies"

#: JSON-LD 1.1's keywords. A processor ignores any other key that starts with "@".
KEYWORDS = frozenset(
    {
        "@base",
        "@container",
        "@context",
        "@direction",
        "@graph",
        "@id",
        "@import",
        "@included",
        "@index",
        "@json",
        "@language",
        "@list",
        "@nest",
        "@none",
        "@prefix",
        "@propagate",
        "@protected",
        "@reverse",
        "@set",
        "@type",
        "@value",
        "@version",
        "@vocab",
    }
)

# rdflib's JSON-LD parser warns about its own internals.
parses_json_ld = pytest.mark.filterwarnings(
    "ignore:ConjunctiveGraph is deprecated:DeprecationWarning"
)


@cache
def _vocabularies() -> dict[tuple[str, str], frozenset[str]]:
    """(namespace, kind) -> the terms of that kind the vocabulary defines.

    The pinned lists are written by ``scripts/pin_vocabularies.py`` from each
    vocabulary's published RDF: the first line is the namespace, then one
    ``<kind> <name>`` per term. The platform's own terms are declared in code.
    """
    defined = {
        (EDP, "class"): EDP_CLASSES,
        (EDP, "property"): EDP_PROPERTIES,
    }
    for path in sorted(VOCABULARIES.glob("*.txt")):
        lines = path.read_text(encoding="utf-8").splitlines()
        namespace = lines[0].removeprefix("# ")
        terms = [line.split() for line in lines if not line.startswith("#")]
        for kind in ("class", "property"):
            defined[namespace, kind] = frozenset(n for k, n in terms if k == kind)
    return defined


@cache
def _described() -> dict[str, frozenset[str]]:
    """Namespace -> every name its pinned RDF describes, of any kind, individuals too."""
    described = {}
    for path in sorted(VOCABULARIES.glob("*.txt")):
        lines = path.read_text(encoding="utf-8").splitlines()
        names = (line.split()[1] for line in lines if not line.startswith("#"))
        described[lines[0].removeprefix("# ")] = frozenset(names)
    return described


def _is_defined(iri: str, kind: str) -> bool:
    """Whether a vocabulary defines the IRI as a term of this kind."""
    return any(
        iri.startswith(namespace) and iri.removeprefix(namespace) in terms
        for (namespace, of_kind), terms in _vocabularies().items()
        if of_kind == kind
    )


def _json_ld(document: dict[str, Any]) -> dict[str, Any]:
    """The document as a processor reads it, without fetching anything.

    The schema.org document names schema.org's own context by URL, which declares
    schema.org as the vocabulary of every key; that declaration stands in for it.
    """
    if document.get("@context") == SCHEMA:
        return {**document, "@context": {"@vocab": SCHEMA}}
    return document


def _graph(document: dict[str, Any]) -> Graph:
    """The default graph, which is all a plain-``Graph`` consumer reads."""
    return Graph().parse(data=json.dumps(_json_ld(document)), format="json-ld")


def _published_terms(documents: list[dict[str, Any]]) -> set[tuple[str, str]]:
    """Every class and every predicate the documents state, with which of the two."""
    terms: set[tuple[str, str]] = set()
    for document in documents:
        for _, predicate, value in _graph(document):
            if predicate == RDF.type:
                terms.add((str(value), "class"))
            else:
                terms.add((str(predicate), "property"))
    return terms


def _context_terms() -> dict[str, str]:
    """Each key the JSON-LD context declares -> the IRI it expands to."""
    context = json_ld_context(BASE)
    expanded = {}
    for key, definition in context.items():
        if isinstance(definition, dict):
            prefix, _, name = definition["@id"].partition(":")
            namespace = context.get(prefix)
            expanded[key] = (
                f"{namespace}{name}" if isinstance(namespace, str) else definition["@id"]
            )
    return expanded


def _dropped(node: Any, context: dict[str, Any]) -> Iterator[str]:
    """The keys a JSON-LD processor would ignore without a word.

    A key is kept if it is a keyword, a term of the active context, or a compact or
    absolute IRI (it contains a colon; whether it names a real term is checked on the
    graph), or if the context declares a ``@vocab``. Anything else is dropped.
    """
    if isinstance(node, list):
        for item in node:
            yield from _dropped(item, context)
    elif isinstance(node, dict):
        local = node.get("@context")
        if isinstance(local, dict):
            context = {**context, **local}
        for key, value in node.items():
            if key == "@context":
                continue
            if key.startswith("@"):
                if key not in KEYWORDS:
                    yield key
            elif key not in context and ":" not in key and "@vocab" not in context:
                yield key
            yield from _dropped(value, context)


def test_no_key_of_a_published_document_is_dropped_by_a_json_ld_processor() -> None:
    dropped = {
        str(document.get("@type")): keys
        for document in _linked_data(BASE)
        if (keys := sorted(_dropped(_json_ld(document), {})))
    }
    assert dropped == {}


@parses_json_ld
def test_every_predicate_and_class_published_is_a_term_of_its_vocabulary() -> None:
    # As what it is: a property used as a class (odrl:permission for odrl:Permission)
    # is a term of the vocabulary and still a statement nobody can interpret.
    published = _published_terms(_linked_data(BASE))
    undefined = [(term, kind) for term, kind in published if not _is_defined(term, kind)]
    assert sorted(undefined) == []


@parses_json_ld
def test_every_value_published_in_a_pinned_vocabulary_is_a_term_it_describes() -> None:
    # A value is a claim too: ldqd:completeness misspelled, or an ODRL action ODRL never
    # defined, would be a dimension or a permission nobody can interpret.
    values = {
        str(value)
        for document in _linked_data(BASE)
        for _, predicate, value in _graph(document)
        if predicate != RDF.type and isinstance(value, URIRef)
    }
    undescribed = [
        value
        for value in values
        for namespace, names in _described().items()
        # The namespace itself names the vocabulary (a catalog conforms to DCAT).
        if value.startswith(namespace)
        and value != namespace
        and value.removeprefix(namespace) not in names
    ]
    assert sorted(undescribed) == []
    assert "http://www.w3.org/2016/05/ldqd#completeness" in values


@parses_json_ld
def test_every_value_published_in_the_platform_namespace_is_one_it_declares() -> None:
    # An edp: IRI used as a value (a metric) must resolve to its definition in the
    # vocabulary like any term (ADR 0006), and a value an authority defines is the
    # authority's concept, never an edp: one.
    values = {
        str(value)
        for document in _linked_data(BASE)
        for _, predicate, value in _graph(document)
        if predicate != RDF.type and str(value).startswith(EDP)
    }
    # A rule a schema states and cannot express is published there, not in RDF.
    assert values | set(_stated_rules()) == {f"{EDP}{term}" for term in EDP_INDIVIDUALS}


def test_every_term_the_context_declares_is_a_property_of_its_vocabulary() -> None:
    # The context is published on its own (/context.jsonld), so a term it declares and
    # no document happens to use is checked here.
    undefined = {
        key: iri
        for key, iri in _context_terms().items()
        if not _is_defined(iri, "property")
    }
    assert undefined == {}


@parses_json_ld
def test_every_literal_has_a_datatype_rdf_defines() -> None:
    # A typed literal whose datatype is unknown is opaque: a misspelled xsd:dateTime
    # turns a timestamp into a string nobody can compare.
    datatypes = {
        str(value.datatype)
        for document in _linked_data(BASE)
        for value in _graph(document).objects()
        if isinstance(value, Literal) and value.datatype is not None
    }
    assert sorted(d for d in datatypes if URIRef(d) not in XSD) == []


@parses_json_ld
def _stated_rules() -> list[str]:
    """The rules the published schemas state and cannot express (ADR 0013): each an
    ``edp:`` individual, of the class ``edp:UnexpressedRule``."""
    return [
        str(entry["rule"])
        for schema in SCHEMAS.values()
        for entry in schema.export().get(KEYWORD, [])
    ]


@parses_json_ld
def test_every_edp_term_declared_is_published() -> None:
    # The converse: the declaration lists the platform's vocabulary, not terms once used.
    # A schema's statement of a rule publishes the rule's class too.
    published = (
        _published_terms(_linked_data(BASE))
        | {(iri, "property") for iri in _context_terms().values()}
        | ({(f"{EDP}UnexpressedRule", "class")} if _stated_rules() else set())
    )
    used = {(t.removeprefix(EDP), kind) for t, kind in published if t.startswith(EDP)}
    declared = {(t, "class") for t in EDP_CLASSES} | {
        (t, "property") for t in EDP_PROPERTIES
    }
    assert sorted(declared - used) == []


def _named_graphs(node: Any, top: bool = True) -> Iterator[str]:
    """Where a document opens a graph other than the default one.

    ``@graph`` is the default graph only at the top, next to ``@context`` alone; with an
    ``@id`` or any other key beside it, or deeper in, it is a named graph.
    """
    if isinstance(node, list):
        for item in node:
            yield from _named_graphs(item, top=False)
    elif isinstance(node, dict):
        if "@graph" in node and not (top and set(node) <= {"@context", "@graph"}):
            yield str(node.get("@id", "a blank node"))
        for key, value in node.items():
            if key != "@context":
                yield from _named_graphs(value, top=False)


@parses_json_ld
def test_every_published_document_states_its_facts_in_the_default_graph() -> None:
    # A node with both @id and @graph makes a named graph, which a plain-Graph consumer
    # reads as nothing at all; only the end-to-end validation used to catch it (#109).
    for document in _linked_data(BASE):
        assert list(_named_graphs(document)) == []
        assert len(_graph(document)) > 0


@parses_json_ld
def test_a_version_has_its_bundle_as_its_provenance() -> None:
    # PROV-AQ's link from an entity to its provenance: what a consumer holding only the
    # version follows to find who and what produced it.
    reading = identity.base_data_version_uri(BASE, I, "2026-01", 2)
    gdp = identity.product_version_uri(BASE, "monthly_gdp", "2026-01", 2)
    has_provenance = URIRef(f"{PROV}has_provenance")
    links = set()
    for document in _linked_data(BASE):
        if document.get("@graph"):
            links |= set(_graph(document).subject_objects(has_provenance))
    assert {
        (URIRef(reading), URIRef(f"{reading}/prov")),
        (URIRef(gdp), URIRef(f"{gdp}/prov")),
    } <= links
