"""The DCAT 3 profile (ADR 0007, decision 6): its DCTAP table, and each version on it.

The profile's constraints are a DCMI Tabular Application Profile in
``docs/schemas/profile/<version>/``, with its prefixes in a second table, as the DCTAP
primer proposes. This reads the table the way ``docs/PROFILE.md`` says to read it, and
checks three things:

- it is a DCTAP table: the primer's twelve elements, with values from its sets;
- it mints nothing: every property is a term of DCMI Metadata Terms, DQV or ODRL that its
  pinned vocabulary defines (``rdf:type`` aside), and none is of the fifteen-element
  namespace;
- every version the catalog publishes conforms, and a version that breaks a constraint
  does not.
"""

from __future__ import annotations

import csv
import json
import re
from copy import deepcopy
from datetime import UTC, datetime
from functools import cache
from pathlib import Path
from typing import Any

import pytest
from rdflib import RDF, BNode, Graph, Literal, URIRef
from rdflib.namespace import XSD
from rdflib.term import Node

from datamesh.adapters.standards import dcat
from datamesh.adapters.standards.namespaces import DCAT, DCT, DQV, EDP, LDQD, ODRL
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

# rdflib's JSON-LD parser warns about its own internals.
pytestmark = pytest.mark.filterwarnings(
    "ignore:ConjunctiveGraph is deprecated:DeprecationWarning"
)

ROOT = Path(__file__).resolve().parents[2]
PROFILE = ROOT / "docs" / "schemas" / "profile" / "1-0-0"
VOCABULARIES = Path(__file__).parent / "vocabularies"

#: The DCTAP primer's elements, in the order the table gives them.
ELEMENTS = [
    "shapeID",
    "shapeLabel",
    "propertyID",
    "propertyLabel",
    "mandatory",
    "repeatable",
    "valueNodeType",
    "valueDataType",
    "valueShape",
    "valueConstraint",
    "valueConstraintType",
    "note",
]
#: The primer's starter set of value constraint types.
CONSTRAINT_TYPES = frozenset(
    {"picklist", "IRIstem", "pattern", "languageTag"}
    | {"minLength", "maxLength", "minInclusive", "maxInclusive"}
)
NODE_TYPES = {"iri": URIRef, "literal": Literal, "bnode": BNode}
#: The separator of a picklist's items, which the primer leaves each profile to state.
SEPARATOR = "|"
#: ADR 0007's table: the properties the profile constrains on a version, and nothing else.
DESCRIPTORS = {
    f"{DQV}hasQualityMeasurement",
    f"{DCT}valid",
    f"{DCT}accessRights",
    f"{ODRL}hasPolicy",
    f"{DCT}license",
}
LEGACY_DUBLIN_CORE = "http://purl.org/dc/elements/1.1/"

AT = datetime(2026, 3, 1, 8, 0, tzinfo=UTC)
BASE = "http://catalog.test"
I = "base_industrial_production"  # noqa: E741 - the qualification's symbol
S = "base_services_revenue"


def _table(name: str) -> list[dict[str, str]]:
    with (PROFILE / name).open(newline="", encoding="utf-8") as table:
        return list(csv.DictReader(table))


@cache
def _prefixes() -> dict[str, str]:
    return {row["prefix"]: row["namespace"] for row in _table("prefixes.csv")}


def _expand(term: str) -> str:
    """A compact IRI (``dct:valid``) by its declared prefix; an absolute IRI as it is."""
    prefix, _, name = term.partition(":")
    return f"{_prefixes()[prefix]}{name}" if prefix in _prefixes() else term


@cache
def _shapes() -> dict[str, tuple[dict[str, str], ...]]:
    shapes: dict[str, list[dict[str, str]]] = {}
    for row in _table("profile.csv"):
        shapes.setdefault(row["shapeID"], []).append(row)
    return {shape: tuple(rows) for shape, rows in shapes.items()}


def _value_problems(graph: Graph, value: Node, row: dict[str, str]) -> list[str]:
    where = f"{row['shapeID']} {row['propertyID']}"
    if not isinstance(value, NODE_TYPES[row["valueNodeType"].lower()]):
        return [f"{where}: {value!r} is not a {row['valueNodeType']}"]
    problems = []
    if row["valueDataType"]:
        datatype = (value.datatype if isinstance(value, Literal) else None) or XSD.string
        if str(datatype) != _expand(row["valueDataType"]):
            problems.append(f"{where}: {value!r} is not a {row['valueDataType']}")
    constraint, kind = row["valueConstraint"], row["valueConstraintType"]
    if kind == "picklist":
        allowed = {_expand(item.strip()) for item in constraint.split(SEPARATOR)}
        if str(value) not in allowed:
            problems.append(f"{where}: {value} is not one of {constraint}")
    elif kind == "IRIstem" and not str(value).startswith(_expand(constraint)):
        problems.append(f"{where}: {value} is not under {constraint}")
    elif kind == "pattern" and not re.fullmatch(constraint, str(value)):
        problems.append(f"{where}: {value!r} does not match its pattern")
    if row["valueShape"]:
        problems += _problems(graph, value, row["valueShape"])
    return problems


def _problems(graph: Graph, node: Node, shape: str) -> list[str]:
    """Every way ``node`` breaks ``shape``: cardinality first, then each value."""
    problems = []
    for row in _shapes()[shape]:
        values = list(graph.objects(node, URIRef(_expand(row["propertyID"]))))
        if row["mandatory"] == "TRUE" and not values:
            problems.append(f"{shape} {row['propertyID']}: missing")
        if row["repeatable"] == "FALSE" and len(values) > 1:
            problems.append(f"{shape} {row['propertyID']}: {len(values)} values")
        for value in values:
            problems += _value_problems(graph, value, row)
    return problems


def _completeness_problems(graph: Graph, version: Node) -> list[str]:
    """The note the table cannot express: one measurement is completeness, from 0 to 1."""
    measured = [
        measurement
        for measurement in graph.objects(version, URIRef(f"{DQV}hasQualityMeasurement"))
        if graph.value(measurement, URIRef(f"{DQV}isMeasurementOf"))
        == URIRef(f"{EDP}completenessMetric")
    ]
    if len(measured) != 1:
        return [f"version: {len(measured)} completeness measurements"]
    value = graph.value(measured[0], URIRef(f"{DQV}value"))
    if not isinstance(value, Literal) or not 0 <= float(value) <= 1:
        shown = value.toPython() if isinstance(value, Literal) else value
        return [f"version: completeness {shown} is not from 0 to 1"]
    return []


def conformance_problems(document: dict[str, Any]) -> list[str]:
    """Every way a published document breaks the profile; empty when it conforms.

    The version shape applies to each node with a ``dcat:version``: a version of Base
    Data or of a Data Product (``docs/PROFILE.md``).
    """
    graph = Graph().parse(data=json.dumps(document), format="json-ld")
    versions = set(graph.subjects(URIRef(f"{DCAT}version"), None))
    assert versions, "the document has no version to check"
    return [
        problem
        for version in versions
        for problem in _problems(graph, version, "version")
        + _completeness_problems(graph, version)
    ]


def _reading() -> dict[str, Any]:
    """A Base Data version as the catalog publishes it."""
    return dcat.base_data_dataset(
        base=BASE,
        base_data_id=I,
        version=1,
        value=112.5,
        reference_period="2026-01",
        created_at=AT,
        metadata=BaseDataMetadata(
            technical=TechnicalMetadata(source_system="FIESP_Inbound_API"),
            operational=OperationalMetadata(update_frequency="monthly", last_refresh=AT),
            business=BusinessMetadata(domain="industry", description="Industrial."),
            governance=GovernanceMetadata(
                owner_domain="economic_indicators", applicable_laws=["not_applicable"]
            ),
            provenance=Provenance(
                extraction_timestamp=AT,
                reference_period="2026-01",
                raw_data_pointer="https://mock-api.local/fiesp/industrial/2026-01",
            ),
        ),
    )


def _product() -> dict[str, Any]:
    """A Data Product version as the catalog publishes it, scored as well."""
    return dcat.product_dataset(
        base=BASE,
        product_id="monthly_gdp",
        version=1,
        value=249.68,
        created_at=AT,
        metadata=DataProductMetadata(
            technical=TechnicalMetadata(source_system="internal_orchestrator"),
            operational=OperationalMetadata(last_refresh=AT, data_quality_score=98.5),
            business=BusinessMetadata(domain="macro", description="Monthly GDP."),
            governance=GovernanceMetadata(
                owner_domain="economic_indicators", applicable_laws=["not_applicable"]
            ),
            reference_period="2026-01",
            composition_lineage=[
                CompositionLineageEntry(
                    base_data_id=dependency,
                    reference_period="2026-01",
                    version=1,
                    timestamp_used=AT,
                    applicable_laws=["not_applicable"],
                )
                for dependency in (I, S)
            ],
            laws_not_inherited=[],
            rule_id="calc_gdp_weighted_avg",
            rule_version="v2.1",
        ),
        dependencies=[I, S],
        inputs=[OperationalMetadata(update_frequency="monthly", last_refresh=AT)],
    )


def test_the_profile_is_a_dctap_table() -> None:
    with (PROFILE / "profile.csv").open(newline="", encoding="utf-8") as table:
        assert next(csv.reader(table)) == ELEMENTS
    with (PROFILE / "prefixes.csv").open(newline="", encoding="utf-8") as table:
        assert next(csv.reader(table)) == ["prefix", "namespace"]
    for row in _table("profile.csv"):
        assert {row["mandatory"], row["repeatable"]} <= {"TRUE", "FALSE"}
        assert row["valueNodeType"].lower() in NODE_TYPES
        # The primer: "No valueDataType can be used when valueNodeType is either IRI or
        # Bnode."
        assert not (row["valueDataType"] and row["valueNodeType"].lower() != "literal")
        assert bool(row["valueConstraint"]) == bool(row["valueConstraintType"])
        assert row["valueConstraintType"] in CONSTRAINT_TYPES | {""}
        assert row["valueShape"] in set(_shapes()) | {""}
        if row["valueConstraintType"] == "pattern":
            re.compile(row["valueConstraint"])
        compact = [row["propertyID"], row["valueDataType"]]
        compact += row["valueConstraint"].split(SEPARATOR) * (
            row["valueConstraintType"] == "picklist"
        )
        for term in filter(None, compact):
            assert term.partition(":")[0] in _prefixes(), term


def test_the_prefixes_are_the_namespaces_the_platform_publishes() -> None:
    declared = {"dct": DCT, "dqv": DQV, "edp": EDP, "ldqd": LDQD, "odrl": ODRL}
    assert {prefix: _prefixes()[prefix] for prefix in declared} == declared


def test_the_profile_mints_no_property() -> None:
    # ADR 0007: DCMI Metadata Terms, never the fifteen elements; DQV and ODRL otherwise.
    properties = {_expand(row["propertyID"]) for row in _table("profile.csv")}
    assert not [p for p in properties if p.startswith(LEGACY_DUBLIN_CORE)]
    terms = properties - {str(RDF.type)}
    assert all(p.startswith((DCT, DQV, ODRL)) for p in terms)
    pinned = {
        namespace: {line.split()[1] for line in body[1:] if line.startswith("property ")}
        for path in VOCABULARIES.glob("*.txt")
        for body in [path.read_text(encoding="utf-8").splitlines()]
        for namespace in [body[0].removeprefix("# ")]
    }
    undefined = [
        p
        for p in terms
        if not any(
            p.startswith(ns) and p.removeprefix(ns) in names
            for ns, names in pinned.items()
        )
    ]
    assert undefined == []
    version = {_expand(row["propertyID"]) for row in _shapes()["version"]}
    assert version == DESCRIPTORS


@pytest.mark.parametrize("document", [_reading, _product], ids=["base_data", "product"])
def test_every_version_the_catalog_publishes_conforms(document: Any) -> None:
    assert conformance_problems(document()) == []


def _without(key: str) -> dict[str, Any]:
    document = _reading()
    del document[key]
    return document


def _with(key: str, value: Any) -> dict[str, Any]:
    document = _reading()
    document[key] = value
    return document


def _policy_without_its_name() -> dict[str, Any]:
    document = deepcopy(_reading())
    del document["odrl:hasPolicy"]["dct:identifier"]
    return document


def _measured(value: float | None) -> dict[str, Any]:
    document = deepcopy(_reading())
    measurements = document["dqv:hasQualityMeasurement"]
    if value is None:
        measurements.clear()
    else:
        measurements[0]["dqv:value"] = value
    return document


@pytest.mark.parametrize(
    ("broken", "problem"),
    [
        (lambda: _without("dct:valid"), "version dct:valid: missing"),
        (lambda: _with("dct:valid", "since the last refresh"), "does not match"),
        (
            lambda: _with(
                "dct:accessRights",
                [{"@id": f"{BASE}/rights/a"}, {"@id": f"{BASE}/rights/b"}],
            ),
            "version dct:accessRights: 2 values",
        ),
        (
            lambda: _with("dct:accessRights", {"@id": f"{BASE}/rights/open"}),
            "is not under",
        ),
        (_policy_without_its_name, "policy dct:identifier: missing"),
        (lambda: _measured(None), "version dqv:hasQualityMeasurement: missing"),
        (lambda: _measured(1.5), "completeness 1.5"),
    ],
    ids=[
        "no validity",
        "validity not an interval",
        "two access rights",
        "access rights outside the EU table",
        "policy without its name",
        "no measurement",
        "completeness above 1",
    ],
)
def test_a_version_that_breaks_a_constraint_does_not_conform(
    broken: Any, problem: str
) -> None:
    problems = conformance_problems(broken())
    assert any(problem in found for found in problems), problems
