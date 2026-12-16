"""The statistical projection is a well-formed RDF Data Cube (ADR 0009, #27).

The W3C Recommendation states its integrity constraints as SPARQL ASK queries, each true
when a cube breaks it. They run here as the Recommendation writes them:

- over the projection of a product whose January was revised after February was
  computed;
- after the Recommendation's normalization algorithm;
- with the SDMX-RDF vocabulary that the cube's terms come from.

The queries and the vocabulary are pinned in ``tests/unit/data_cube/`` by
``scripts/pin_data_cube.py``. Conformance is then a check an outside authority wrote,
not a claim of this project (F-002).

A constraint that holds is one of two things, and they are never added up (#194):

- **verified**: the cube has what the constraint is about, and a negative control shows
  that breaking it is noticed;
- **vacuous**: the cube has nothing the constraint is about, so it holds whatever the cube
  says. No feature is added to the cube, or to a control, to make such a constraint bite.

Which one it is comes from the constraint's own query (``_premise``), not from a list
someone wrote.
"""

from __future__ import annotations

import json
import random
import re
from collections.abc import Callable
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


#: What ends a premise: the conditions a query tests on what it has matched.
_CONDITION = re.compile(r"(FILTER\s+NOT\s+EXISTS|FILTER|HAVING)\s*(?=[({])")
_CLOSING = {"(": ")", "{": "}"}
#: A subquery's aggregation, around the pattern it counts over. It has a group exactly
#: where the pattern has a match; rdflib also returns one for no match, so it goes too.
_AGGREGATION = re.compile(r"SELECT[^{}]*WHERE|GROUP\s+BY[^{}]*")


def _premise(query: str) -> str:
    """The query without its conditions: what a graph must have for it to apply at all.

    Each constraint reads "for every X, Y holds", as the query "is there an X without Y?".
    Without its conditions the query asks "is there an X?". If there is none, the
    constraint holds for nothing.
    """
    while found := _CONDITION.search(query):
        opening = query[found.end()]
        depth = 0
        for end in range(found.end(), len(query)):
            depth += (query[end] == opening) - (query[end] == _CLOSING[opening])
            if depth == 0:
                break
        query = query[: found.start()] + query[end + 1 :]
    return _AGGREGATION.sub("", query)


def vacuous(graph: Graph) -> list[str]:
    """The constraints that find nothing in the graph to be about, by their queries."""
    prefixes = _pinned()["prefixes"]
    return [
        name
        for name, queries in _pinned()["constraints"].items()
        if not any(
            graph.query(f"{prefixes}\n{_premise(query)}").askAnswer for query in queries
        )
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


def _changed(kind: str, change: Any) -> Any:
    """A change to the first node of one type; the rest of the document stays."""

    def apply(document: dict[str, Any]) -> dict[str, Any]:
        nodes = list(document["@graph"])
        at = next(i for i, node in enumerate(nodes) if node.get("@type") == kind)
        nodes[at : at + 1] = change(nodes[at])
        return {**document, "@graph": nodes}

    return apply


def _without(kind: str, member: str) -> Any:
    return _changed(kind, lambda n: [{k: v for k, v in n.items() if k != member}])


def _in_two_data_sets(observation: dict[str, Any]) -> list[dict[str, Any]]:
    other = {
        "@id": f"{BASE}/another-cube",
        "@type": "qb:DataSet",
        "qb:structure": {"@id": f"{CUBE}#structure"},
    }
    both = [observation["qb:dataSet"], {"@id": other["@id"]}]
    return [other, {**observation, "qb:dataSet": both}]


def _with_two_structures(data_set: dict[str, Any]) -> list[dict[str, Any]]:
    other = {
        "@id": f"{CUBE}#another-structure",
        "@type": "qb:DataStructureDefinition",
        "qb:component": [{"@id": f"{CUBE}#refPeriod"}, {"@id": f"{CUBE}#obsValue"}],
    }
    both = [data_set["qb:structure"], {"@id": other["@id"]}]
    return [other, {**data_set, "qb:structure": both}]


def _without_its_measure(structure: dict[str, Any]) -> list[dict[str, Any]]:
    kept = [c for c in structure["qb:component"] if "qb:measure" not in c]
    return [{**structure, "qb:component": kept}]


#: One control per way a constraint can be broken in this cube: ``(change, whether the
#: SDMX-RDF vocabulary is loaded)``. IC-1 and IC-2 can be broken in two ways each, by
#: having none of what they ask for or more than one.
CONTROLS: dict[str, dict[str, tuple[Any, bool]]] = {
    "IC-1": {
        "no data set": (_without("qb:Observation", "qb:dataSet"), True),
        "two data sets": (_changed("qb:Observation", _in_two_data_sets), True),
    },
    "IC-2": {
        "no structure": (_without("qb:DataSet", "qb:structure"), True),
        "two structures": (_changed("qb:DataSet", _with_two_structures), True),
    },
    "IC-3": {
        "no measure in the structure": (
            _changed("qb:DataStructureDefinition", _without_its_measure),
            True,
        )
    },
    # Without SDMX-RDF, the dimension has no declared range.
    "IC-4": {"a dimension with no range": (lambda document: document, False)},
    "IC-11": {
        "no period": (_without("qb:Observation", "sdmx-dimension:refPeriod"), True)
    },
    # A revision kept as a second observation is the option ADR 0009 rejected.
    "IC-12": {"two revisions of one period": (_with_revision_as_observation, True)},
    "IC-14": {"no value": (_without("qb:Observation", "sdmx-measure:obsValue"), True)},
}


@pytest.mark.parametrize(
    ("broken", "change", "vocabulary"),
    [
        pytest.param(name, change, vocabulary, id=f"{name}: {what}")
        for name, ways in CONTROLS.items()
        for what, (change, vocabulary) in ways.items()
    ],
)
def test_breaking_a_constraint_the_cube_is_subject_to_is_noticed(
    broken: str, change: Any, vocabulary: bool
) -> None:
    assert violated(_graph(change(_cube()), vocabulary=vocabulary)) == [broken]


def test_every_constraint_is_verified_by_a_control_or_is_vacuous(
    record_testsuite_property: Callable[[str, object], None],
) -> None:
    # The two categories a conformance claim reports. A cube that gains a slice, a code
    # list or a measure dimension makes a constraint apply, which fails here until it has
    # a control; so does a constraint that a new pin adds.
    nothing_to_check = vacuous(_graph(_cube()))
    applicable = [
        name for name in _pinned()["constraints"] if name not in nothing_to_check
    ]
    assert applicable == list(CONTROLS)
    assert nothing_to_check == [
        "IC-5",  # no dimension whose values are concepts, so none needs a code list
        "IC-6",  # no component declared optional
        "IC-7",  # no slice key (nor for IC-8)
        "IC-8",
        "IC-9",  # no slice (nor for IC-10)
        "IC-10",
        "IC-13",  # no component declared required
        "IC-15",  # no measure dimension (nor for IC-16 and IC-17)
        "IC-16",
        "IC-17",
        "IC-18",  # no slice
        "IC-19",  # no code list
    ]
    # For the ledger of measures, which reports the two apart (scripts/metrics_ledger.py).
    record_testsuite_property("conformance_verified:RDF Data Cube", len(applicable))
    record_testsuite_property("conformance_vacuous:RDF Data Cube", len(nothing_to_check))


#: Not a cube of this platform: a graph with each feature that its cubes lack.
_EVERY_FEATURE = """
@prefix qb: <http://purl.org/linked-data/cube#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix : <http://example.org/> .
:set a qb:DataSet ; qb:structure :dsd ; qb:slice :slice .
:dsd a qb:DataStructureDefinition ; qb:sliceKey :key ; qb:component
    [ qb:componentProperty :dimension ; qb:componentRequired true ] ,
    [ qb:componentProperty :measure ; qb:componentRequired false ] ,
    [ qb:componentProperty qb:measureType ] .
:dimension a qb:DimensionProperty ; rdfs:range skos:Concept ; qb:codeList :scheme .
:scheme a skos:ConceptScheme .
:measure a qb:MeasureProperty .
qb:measureType a qb:DimensionProperty .
:key a qb:SliceKey ; qb:componentProperty :dimension .
:slice a qb:Slice ; qb:sliceStructure :key ; qb:observation :observation .
:observation a qb:Observation ; qb:dataSet :set ; :dimension :code ;
    qb:measureType :measure ; :measure 1 .
"""


def test_a_constraint_is_called_vacuous_only_when_its_feature_is_absent() -> None:
    # "Vacuous" is a claim too: a premise that could match nothing would look the same as
    # a feature the cube lacks. This proves the classification, and no conformance.
    features = Graph().parse(data=_EVERY_FEATURE, format="turtle")
    cube = _graph(_cube())
    assert vacuous(features + cube) == []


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
