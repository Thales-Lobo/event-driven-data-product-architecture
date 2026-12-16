"""OpenLineage events conform to the spec and say what the platform claims (#124, no I/O).

The run identity of each event is checked in ``test_projections.py``. These tests check
the rest, for every kind of event (an ingestion, a recalculation) and both types the
platform emits (START, COMPLETE):

- the event is a ``RunEvent`` of the spec version its ``schemaURL`` names, and every
  facet is valid against the definition its ``_schemaURL`` points to, offline, against
  the copies ``scripts/pin_openlineage_schemas.py`` pinned and the platform's own facet
  schemas in ``docs/schemas/openlineage/``;
- each facet sits where its kind belongs (a dataset facet on a dataset, not a job's);
- what the events claim: a recalculation read its composition lineage, at the exact
  versions used, under a versioned rule, started by a Base Data update.

Format keywords (``uri``, ``date-time``) are annotations in JSON Schema 2020-12 and are
not asserted here; the values are built by ``identity`` and ``isoformat``.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import UTC, datetime
from functools import cache
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

from datamesh.adapters.standards import identity, openlineage
from datamesh.domain.metadata import CompositionLineageEntry

PINNED = Path(__file__).parent / "openlineage_schemas"
OWN = Path(__file__).resolve().parents[2] / "docs" / "schemas" / "openlineage"

BASE = "http://catalog.test"
NAMESPACE = "datamesh"
AT = datetime(2026, 3, 1, 8, 0, tzinfo=UTC)
READ = datetime(2026, 3, 1, 7, 59, tzinfo=UTC)
I = "base_industrial_production"  # noqa: E741 - the qualification's symbol
S = "base_services_revenue"
GDP = "monthly_gdp"

#: January's corrected GDP: the industrial correction (v2) and the services reading (v1).
LINEAGE = [
    CompositionLineageEntry(
        base_data_id=I,
        reference_period="2026-01",
        version=2,
        timestamp_used=READ,
        applicable_laws=["not_applicable"],
    ),
    CompositionLineageEntry(
        base_data_id=S,
        reference_period="2026-01",
        version=1,
        timestamp_used=READ,
        applicable_laws=["not_applicable"],
    ),
]


def _ingestion(event_type: openlineage.EventType = "COMPLETE") -> dict[str, Any]:
    return openlineage.base_data_run_event(
        event_type=event_type,
        base=BASE,
        namespace=NAMESPACE,
        base_data_id=I,
        version=2,
        value=113.0,
        reference_period="2026-01",
        source_system="FIESP_Inbound_API",
        owner_domain="economic_indicators",
        description="Industrial production.",
        occurred_at=AT,
    )


def _recalculation(event_type: openlineage.EventType = "COMPLETE") -> dict[str, Any]:
    return openlineage.product_run_event(
        event_type=event_type,
        base=BASE,
        namespace=NAMESPACE,
        product_id=GDP,
        reference_period="2026-01",
        version=2,
        value=249.68,
        rule_id="calc_gdp_weighted_avg",
        rule_version="v2.1",
        owner_domain="economic_indicators",
        description="Monthly GDP.",
        lineage=LINEAGE,
        triggered_by=I,
        occurred_at=AT,
    )


def _events() -> dict[str, dict[str, Any]]:
    return {
        f"{kind} {event_type}": build(event_type)
        for kind, build in (("ingestion", _ingestion), ("recalculation", _recalculation))
        for event_type in ("START", "COMPLETE")
    }


@cache
def _registry() -> Registry[Any]:
    """The pinned spec schemas, by the URL they were read from, and the platform's own."""
    resources = []
    lines = (PINNED / "PINNED.txt").read_text(encoding="utf-8").splitlines()
    for url in (line.split()[0] for line in lines if not line.startswith("#")):
        path = PINNED / url.removeprefix("https://openlineage.io/spec/")
        contents = json.loads(path.read_text(encoding="utf-8"))
        resources.append((url, DRAFT202012.create_resource(contents)))
    for path in sorted(OWN.rglob("*.json")):
        contents = json.loads(path.read_text(encoding="utf-8"))
        resources.append((contents["$id"], Resource.from_contents(contents)))
    return Registry().with_resources(resources)


def _errors(instance: Any, url: str) -> list[str]:
    """Why ``instance`` is not valid against the schema at ``url``; none if it is."""
    validator = Draft202012Validator({"$ref": url}, registry=_registry())
    return sorted(
        f"{'/'.join(map(str, error.absolute_path))}: {error.message}"
        for error in validator.iter_errors(instance)
    )


def _facets(event: dict[str, Any]) -> Iterator[tuple[str, str, dict[str, Any]]]:
    """(where, the kind of facet that place takes, the facet) for every facet.

    Every run, job and dataset the platform emits has facets, so a missing ``facets``
    key fails here rather than leaving nothing to check.
    """
    for name, facet in event["run"]["facets"].items():
        yield f"run.{name}", "RunFacet", facet
    for name, facet in event["job"]["facets"].items():
        yield f"job.{name}", "JobFacet", facet
    for side, kind in (
        ("inputs", "InputDatasetFacet"),
        ("outputs", "OutputDatasetFacet"),
    ):
        for dataset in event[side]:
            where = f"{side}.{dataset['name']}"
            for name, facet in dataset["facets"].items():
                yield f"{where}.{name}", "DatasetFacet", facet
            for name, facet in dataset.get(f"{side[:-1]}Facets", {}).items():
                yield f"{where}.{name}", kind, facet


def test_every_event_is_a_run_event_of_the_spec_version_it_names() -> None:
    errors = {
        name: _errors(event, event["schemaURL"]) for name, event in _events().items()
    }
    assert {name: e for name, e in errors.items() if e} == {}


def test_every_facet_is_valid_against_the_definition_its_schema_url_points_to() -> None:
    # The spec's _schemaURL is a JSON Pointer to the facet's definition: a URL without
    # one names a whole schema document, which any object satisfies.
    invalid = {
        f"{name}: {where}": errors
        for name, event in _events().items()
        for where, _, facet in _facets(event)
        if (errors := _errors(facet, facet["_schemaURL"]))
        or "#/$defs/" not in facet["_schemaURL"]
    }
    assert invalid == {}


def test_every_facet_sits_where_its_kind_belongs() -> None:
    # A JobFacet on a dataset validates (both are a producer and a schema URL), and is
    # still a statement about a job where a consumer looks for one about a dataset.
    misplaced = {}
    for name, event in _events().items():
        for where, kind, facet in _facets(event):
            definition = _registry().resolver().lookup(facet["_schemaURL"]).contents
            base = definition["allOf"][0]["$ref"]
            if not base.endswith(f"#/$defs/{kind}"):
                misplaced[f"{name}: {where}"] = base
    assert misplaced == {}


def test_every_facet_is_under_the_name_its_schema_gives_it() -> None:
    # A consumer finds a facet by its name ("nominalTime", "schema"): each facet's schema
    # document declares that name as the property holding the definition.
    misnamed = {}
    for name, event in _events().items():
        for where, _, facet in _facets(event):
            document, _, pointer = facet["_schemaURL"].partition("#")
            properties = _registry().resolver().lookup(document).contents["properties"]
            [expected] = [
                key for key, value in properties.items() if value["$ref"] == f"#{pointer}"
            ]
            if not where.endswith(f".{expected}"):
                misnamed[f"{name}: {where}"] = expected
    assert misnamed == {}


def test_every_event_and_facet_names_the_platform_as_its_producer() -> None:
    producers = {
        producer
        for event in _events().values()
        for producer in [event["producer"]]
        + [facet["_producer"] for _, _, facet in _facets(event)]
    }
    assert producers == {openlineage.PRODUCER}


@pytest.mark.parametrize("build", [_ingestion, _recalculation])
def test_only_a_completed_run_has_an_output(build: Any) -> None:
    # A START announces the run before anything is written: an output on it would claim a
    # version that may never be committed.
    start, complete = build("START"), build("COMPLETE")
    assert (start["eventType"], complete["eventType"]) == ("START", "COMPLETE")
    assert (len(start["outputs"]), len(complete["outputs"])) == (0, 1)


@pytest.mark.parametrize(
    ("build", "job_type"), [(_ingestion, "INGESTION"), (_recalculation, "RECALCULATION")]
)
def test_a_job_is_a_streaming_job_owned_by_a_domain(build: Any, job_type: str) -> None:
    # Event-driven: each run handles one event as it arrives, which OpenLineage calls
    # STREAMING; and every job and asset belongs to a domain, as in a data mesh.
    event = build("COMPLETE")
    [output] = event["outputs"]
    kind = event["job"]["facets"]["jobType"]
    assert (kind["processingType"], kind["integration"], kind["jobType"]) == (
        "STREAMING",
        "DATAMESH",
        job_type,
    )
    owners = [{"name": "economic_indicators", "type": "DOMAIN"}]
    assert event["job"]["facets"]["ownership"]["owners"] == owners
    assert output["facets"]["ownership"]["owners"] == owners


@pytest.mark.parametrize(("build", "asset"), [(_ingestion, I), (_recalculation, GDP)])
def test_an_output_is_one_observation_of_a_value_a_period_and_a_version(
    build: Any, asset: str
) -> None:
    [output] = build("COMPLETE")["outputs"]
    fields = output["facets"]["schema"]["fields"]
    assert [(field["name"], field["type"]) for field in fields] == [
        (asset, "double"),
        ("reference_period", "string"),
        ("version", "integer"),
    ]
    assert output["outputFacets"]["outputStatistics"]["rowCount"] == 1


def test_a_recalculation_read_its_composition_lineage_at_the_versions_used() -> None:
    event = _recalculation()
    read = [
        (
            dataset["namespace"],
            dataset["name"],
            dataset["facets"]["version"]["datasetVersion"],
            dataset["facets"]["datamesh_asset"]["assetUri"],
            dataset["facets"]["datamesh_asset"]["referencePeriod"],
            dataset["facets"]["datamesh_asset"]["usedAt"],
        )
        for dataset in event["inputs"]
    ]
    assert read == [
        (
            NAMESPACE,
            f"base_data.{base_data_id}",
            f"2026-01/v{version}",
            identity.base_data_version_uri(BASE, base_data_id, "2026-01", version),
            "2026-01",
            READ.isoformat(),
        )
        for base_data_id, version in ((I, 2), (S, 1))
    ]


def test_a_recalculations_output_is_the_product_version_and_its_lineage() -> None:
    [output] = _recalculation()["outputs"]
    asset = output["facets"]["datamesh_asset"]
    uri = identity.product_version_uri(BASE, GDP, "2026-01", 2)
    assert (output["namespace"], output["name"]) == (NAMESPACE, f"data_product.{GDP}")
    assert output["facets"]["version"]["datasetVersion"] == "2026-01/v2"
    assert (asset["assetUri"], asset["provenanceUri"]) == (uri, f"{uri}/prov")
    assert (asset["observationValue"], asset["referencePeriod"]) == (249.68, "2026-01")
    assert asset["compositionLineage"] == [
        {
            "baseDataId": base_data_id,
            "referencePeriod": "2026-01",
            "version": version,
            "timestampUsed": READ.isoformat(),
            "assetUri": identity.base_data_version_uri(
                BASE, base_data_id, "2026-01", version
            ),
        }
        for base_data_id, version in ((I, 2), (S, 1))
    ]


def test_a_recalculation_follows_a_versioned_rule_and_names_its_trigger() -> None:
    event = _recalculation()
    rule = event["job"]["facets"]["datamesh_rule"]
    trigger = event["run"]["facets"]["datamesh_trigger"]
    assert event["job"]["name"] == f"recalculate.{GDP}"
    assert (rule["ruleId"], rule["ruleVersion"], rule["planUri"]) == (
        "calc_gdp_weighted_avg",
        "v2.1",
        identity.plan_uri(BASE, "calc_gdp_weighted_avg", "v2.1"),
    )
    assert (trigger["triggeredBy"], trigger["triggerType"]) == (I, "base_data.updated")


def test_an_ingestion_reads_its_source_and_writes_the_base_data_version() -> None:
    event = _ingestion()
    [source] = event["inputs"]
    [output] = event["outputs"]
    asset = output["facets"]["datamesh_asset"]
    uri = identity.base_data_version_uri(BASE, I, "2026-01", 2)
    assert event["job"]["name"] == f"ingest.{I}"
    assert (source["namespace"], source["name"]) == ("source://FIESP_Inbound_API", I)
    data_source = source["facets"]["dataSource"]
    assert (data_source["name"], data_source["uri"]) == (
        "FIESP_Inbound_API",
        "source://FIESP_Inbound_API",
    )
    assert (output["namespace"], output["name"]) == (NAMESPACE, f"base_data.{I}")
    assert output["facets"]["version"]["datasetVersion"] == "2026-01/v2"
    assert (asset["assetUri"], asset["provenanceUri"]) == (uri, f"{uri}/prov")
    assert (asset["observationValue"], asset["referencePeriod"]) == (113.0, "2026-01")
