"""The statistical projection is a well-formed RDF Data Cube (ADR 0009, #27).

The W3C Recommendation states its integrity constraints as SPARQL ASK queries, each true
when a cube breaks it. They run here as the Recommendation writes them:

- over the projection of a product whose January was revised after February was
  computed;
- after the Recommendation's normalization algorithm;
- with the SDMX-RDF vocabulary that the cube's terms come from.

The queries and the vocabulary are pinned in ``tests/unit/data_cube/`` by
``scripts/pin_data_cube.py``. Conformance is then a check an outside authority wrote,
not a claim of this project (F-002). Negative controls show that each check used can
fail, so a pass is not a query that matches nothing.
"""

from __future__ import annotations

import json
import random
import re
from datetime import UTC, datetime
from functools import cache
from pathlib import Path
from typing import Any

import pytest
from rdflib import RDF, Graph, Literal, URIRef
from rdflib.namespace import XSD

from datamesh.adapters.standards import datacube, dcat, identity
from datamesh.adapters.standards.namespaces import (
    DATA_CUBE_RECOMMENDATION,
    DCAT,
    DCT,
    PROV,
    QB,
    SDMX_DIMENSION,
    SDMX_MEASURE,
)

pytestmark = [
    pytest.mark.unit,
    # rdflib's JSON-LD parser warns about its own internals.
    pytest.mark.filterwarnings(
        "ignore:ConjunctiveGraph is deprecated:DeprecationWarning"
    ),
]

PINNED = Path(__file__).parent / "data_cube"
BASE = "http://catalog.test"
GDP = "monthly_gdp"
JAN, FEB = "2026-01", "2026-02"
#: In the order they are written: January's correction comes after February.
VERSIONS: list[dict[str, Any]] = [
    {
        "reference_period": p,
        "version": v,
        "value": x,
        "created_at": datetime(2026, 3, d, tzinfo=UTC),
    }
    for d, (p, v, x) in enumerate(
        [(JAN, 1, 249.68), (FEB, 1, 251.2), (JAN, 2, 250.1)], start=1
    )
]
CUBE = identity.product_cube_uri(BASE, GDP)
#: XSD 1.1 Part 2's lexical space of gYearMonth (3.3.13), which rdflib does not check.
G_YEAR_MONTH = re.compile(
    r"-?([1-9][0-9]{3,}|0[0-9]{3})-(0[1-9]|1[0-2])"
    r"(Z|(\+|-)((0[0-9]|1[0-3]):[0-5][0-9]|14:00))?"
)


@cache
def _pinned() -> dict[str, Any]:
    pinned: dict[str, Any] = json.loads(
        (PINNED / "constraints.json").read_text(encoding="utf-8")
    )
    return pinned


def _cube(versions: list[dict[str, Any]] = VERSIONS) -> dict[str, Any]:
    return datacube.data_set(
        base=BASE, product_id=GDP, owner_domain="economic_indicators", versions=versions
    )


def _graph(document: dict[str, Any], *, vocabulary: bool = True) -> Graph:
    """The cube as the constraints read it: with its vocabulary, then normalized."""
    graph = Graph().parse(data=json.dumps(document), format="json-ld")
    if vocabulary:
        for name in ("sdmx-dimension.ttl", "sdmx-measure.ttl"):
            graph.parse(PINNED / name, format="turtle")
    for phase in _pinned()["normalization"]:
        graph.update(phase)
    return graph


def violated(graph: Graph) -> list[str]:
    """The constraints from IC-1 to IC-19 that the graph breaks, by their queries."""
    prefixes = _pinned()["prefixes"]
    return [
        name
        for name, queries in _pinned()["constraints"].items()
        if any(graph.query(f"{prefixes}\n{query}").askAnswer for query in queries)
    ]


def _observations(document: dict[str, Any]) -> list[dict[str, Any]]:
    return [n for n in document["@graph"] if n.get("@type") == "qb:Observation"]


def test_the_pins_are_the_recommendations_queries() -> None:
    pinned = _pinned()
    # The cube's dct:conformsTo and the source of the checks are one document.
    assert pinned["source"] == DATA_CUBE_RECOMMENDATION
    assert list(pinned["constraints"]) == [f"IC-{n}" for n in range(1, 20)]
    queries = [q for qs in pinned["constraints"].values() for q in qs]
    assert all(q.startswith("ASK") for q in queries)
    assert len(queries) == 20  # IC-19 has one query per kind of code list
    assert all(phase.lstrip().startswith("PREFIX") for phase in pinned["normalization"])


def test_a_revised_product_is_a_well_formed_cube() -> None:
    assert violated(_graph(_cube())) == []


def _with_revision_as_observation(document: dict[str, Any]) -> dict[str, Any]:
    """January's superseded revision published as a second observation."""
    superseded = {
        **_observations(document)[0],
        "@id": f"{CUBE}#{JAN}-v1",
        "sdmx-measure:obsValue": {"@value": 249.68, "@type": "xsd:double"},
    }
    return {**document, "@graph": [*document["@graph"], superseded]}


def _without(member: str) -> Any:
    def drop(document: dict[str, Any]) -> dict[str, Any]:
        first, *rest = _observations(document)
        kept = [n for n in document["@graph"] if n.get("@type") != "qb:Observation"]
        reduced = {k: v for k, v in first.items() if k != member}
        return {**document, "@graph": [*kept, reduced, *rest]}

    return drop


@pytest.mark.parametrize(
    ("change", "vocabulary", "broken"),
    [
        pytest.param(_with_revision_as_observation, True, "IC-12", id="vintage"),
        pytest.param(_without("qb:dataSet"), True, "IC-1", id="no-data-set"),
        pytest.param(_without("sdmx-dimension:refPeriod"), True, "IC-11", id="no-period"),
        pytest.param(_without("sdmx-measure:obsValue"), True, "IC-14", id="no-value"),
        pytest.param(lambda d: d, False, "IC-4", id="no-vocabulary"),
    ],
)
def test_each_check_relied_on_fails_when_its_constraint_is_broken(
    change: Any, vocabulary: bool, broken: str
) -> None:
    # A revision kept as a second observation is the option ADR 0009 rejected: IC-12.
    # Without SDMX-RDF, the dimension has no declared range: IC-4.
    assert violated(_graph(change(_cube()), vocabulary=vocabulary)) == [broken]


def test_each_observation_is_its_periods_current_revision() -> None:
    cube = _cube()
    shown = {
        n["sdmx-dimension:refPeriod"]["@value"]: (
            n["prov:wasDerivedFrom"]["@id"],
            n["sdmx-measure:obsValue"]["@value"],
        )
        for n in _observations(cube)
    }
    assert len(shown) == len(_observations(cube)) == 2  # one per period
    for period in (JAN, FEB):
        revisions = [v for v in VERSIONS if v["reference_period"] == period]
        revisions.sort(key=lambda v: v["version"])
        described = dcat.period_dataset(
            base=BASE,
            identifier=GDP,
            is_product=True,
            reference_period=period,
            description="GDP.",
            versions=revisions,
        )
        # The revision DCAT marks current is the one the observation shows, and names.
        current = described["dcat:hasCurrentVersion"]["@id"]
        assert shown[period] == (current, revisions[-1]["value"])
    assert shown[JAN][0] == identity.product_version_uri(BASE, GDP, JAN, 2)


def test_the_cube_does_not_depend_on_the_order_versions_are_read_in() -> None:
    shuffled = VERSIONS[:]
    random.Random(27).shuffle(shuffled)
    assert _cube(shuffled) == _cube(list(reversed(VERSIONS))) == _cube()


def test_every_literal_is_in_the_lexical_space_of_its_datatype() -> None:
    # IC-0, datatype consistency, which is no query: each typed literal checked here.
    graph = Graph().parse(data=json.dumps(_cube()), format="json-ld")
    literals = [o for o in graph.objects() if isinstance(o, Literal) and o.datatype]
    periods = [o for o in literals if o.datatype == XSD.gYearMonth]
    assert len(periods) == 2
    assert all(G_YEAR_MONTH.fullmatch(str(o)) for o in periods)
    others = [o for o in literals if o.datatype != XSD.gYearMonth]
    assert {o.datatype for o in others} == {XSD.double, XSD.integer}
    assert not any(o.ill_typed for o in others)


def test_the_structure_reuses_sdmx_terms_and_mints_none() -> None:
    graph = Graph().parse(data=json.dumps(_cube()), format="json-ld")
    assert set(graph.objects(None, URIRef(f"{QB}dimension"))) == {
        URIRef(f"{SDMX_DIMENSION}refPeriod")
    }
    assert set(graph.objects(None, URIRef(f"{QB}measure"))) == {
        URIRef(f"{SDMX_MEASURE}obsValue")
    }
    assert set(graph.subjects(RDF.type, URIRef(f"{QB}DataSet"))) == {URIRef(CUBE)}
    derived = set(graph.objects(None, URIRef(f"{PROV}wasDerivedFrom")))
    assert derived == {
        URIRef(identity.product_version_uri(BASE, GDP, JAN, 2)),
        URIRef(identity.product_version_uri(BASE, GDP, FEB, 1)),
    }


def test_a_product_series_distributes_its_cube_and_base_data_has_none() -> None:
    def series(is_product: bool) -> Graph:
        document = dcat.dataset_series(
            base=BASE,
            identifier=GDP,
            is_product=is_product,
            description="GDP.",
            versions=[],
        )
        return Graph().parse(data=json.dumps(document), format="json-ld")

    product = series(True)
    [distribution] = product.objects(None, URIRef(f"{DCAT}distribution"))
    assert product.value(distribution, URIRef(f"{DCAT}downloadURL")) == URIRef(CUBE)
    assert product.value(distribution, URIRef(f"{DCT}conformsTo")) == URIRef(
        DATA_CUBE_RECOMMENDATION
    )
    assert list(series(False).objects(None, URIRef(f"{DCAT}distribution"))) == []
