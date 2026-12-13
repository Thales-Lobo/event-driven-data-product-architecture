"""The ``edp:`` vocabulary document is what the code mints (#155, ADR 0006)."""

from __future__ import annotations

from pathlib import Path
from typing import get_args

import export_vocabulary as ev
import pytest
from rdflib import RDF, RDFS, Graph, Namespace, URIRef
from rdflib.namespace import OWL

from datamesh.adapters.standards.namespaces import (
    DPV,
    DQV,
    EDP,
    EDP_CLASSES,
    EDP_DEFINITIONS,
    EDP_INDIVIDUALS,
    EDP_PROPERTIES,
    EDP_SCHEMES,
    FREQUENCY_MAP,
    LAW_MAP,
    LAWS,
    LDQD,
    METRIC_DIMENSIONS,
    SKOS,
)
from datamesh.domain.metadata import ApplicableLaw

ROOT = Path(__file__).resolve().parents[2]
VOCAB = Namespace(EDP)
PINS = ROOT / "tests" / "unit" / "vocabularies"


def _graph(document: str | None = None) -> Graph:
    graph = Graph()
    graph.parse(data=ev.render() if document is None else document, format="turtle")
    return graph


def test_the_committed_vocabulary_is_what_the_code_mints() -> None:
    # The namespace resolves to this file (Pages), so a stale copy would describe terms
    # the platform no longer mints, or miss one it does.
    assert (ROOT / ev.PATH).read_text() == ev.render()


def test_every_term_has_one_kind_and_one_definition() -> None:
    kinds = [EDP_CLASSES, EDP_PROPERTIES, set(EDP_INDIVIDUALS), set(EDP_SCHEMES)]
    assert sum(len(kind) for kind in kinds) == len(set().union(*kinds))
    assert set(EDP_DEFINITIONS) == set().union(*kinds)


def test_the_document_declares_each_term_as_what_it_is() -> None:
    graph = _graph()
    ontology = URIRef(ev.ONTOLOGY)
    assert (ontology, RDF.type, OWL.Ontology) in graph
    expected = {
        **dict.fromkeys(EDP_CLASSES, RDFS.Class),
        **dict.fromkeys(EDP_PROPERTIES, RDF.Property),
        **{term: URIRef(kind) for term, kind in EDP_INDIVIDUALS.items()},
        **dict.fromkeys(EDP_SCHEMES, URIRef(f"{SKOS}ConceptScheme")),
    }
    for term, kind in expected.items():
        assert set(graph.objects(VOCAB[term], RDF.type)) == {kind}, term
        assert graph.value(VOCAB[term], RDFS.isDefinedBy) == ontology
        assert str(graph.value(VOCAB[term], RDFS.comment)) == EDP_DEFINITIONS[term]
        assert graph.value(VOCAB[term], RDFS.label) is not None
    minted = {s for s in graph.subjects() if str(s).startswith(EDP)}
    assert minted == {VOCAB[term] for term in expected}


def test_completeness_is_a_metric_in_a_dimension_ldqd_describes() -> None:
    # ADR 0007, decision 6: DQV leaves metrics to their publishers, so the metric is the
    # platform's, and the dimension is the authority's, checked against its pinned RDF.
    graph = _graph()
    pinned = (ROOT / "tests" / "unit" / "vocabularies" / "ldqd.txt").read_text()
    described = {line.split()[1] for line in pinned.splitlines() if line[0] != "#"}
    assert METRIC_DIMENSIONS["completenessMetric"] == f"{LDQD}completeness"
    for metric, dimension in METRIC_DIMENSIONS.items():
        assert graph.value(VOCAB[metric], URIRef(f"{DQV}inDimension")) == URIRef(
            dimension
        )
        assert dimension.removeprefix(LDQD) in described


def test_the_platform_mints_no_value_an_authority_has() -> None:
    # Every frequency is a concept of the EU table, on_demand included (AS_NEEDED), and
    # every law is named by its authority's identifier or DPV's (ADR 0010, decision 3).
    published = [*FREQUENCY_MAP.values(), *LAW_MAP.values()]
    assert not [iri for iri in published if iri.startswith(EDP)]


def test_the_scheme_lists_exactly_the_iris_each_law_is_published_as() -> None:
    # One source (ADR 0010, decision 5): the codes the model accepts are the scheme's
    # top concepts, and a law no vocabulary describes is described as a dpv:Law.
    graph = _graph()
    top = set(graph.objects(VOCAB["applicableLaws"], URIRef(f"{SKOS}hasTopConcept")))
    assert top == {URIRef(iri) for iri in LAW_MAP.values()}
    assert set(get_args(ApplicableLaw)) == set(LAW_MAP)
    for iri, law in LAWS.items():
        assert URIRef(f"{DPV}Law") in set(graph.objects(URIRef(iri), RDF.type))
        assert graph.value(URIRef(iri), URIRef(f"{DPV}hasJurisdiction")) == URIRef(
            law.jurisdiction
        )


def _undescribed(graph: Graph) -> list[str]:
    """Every IRI the document uses in a pinned vocabulary's namespace that it lacks."""
    pinned = {}
    for path in sorted(PINS.glob("*.txt")):
        lines = path.read_text(encoding="utf-8").splitlines()
        names = {line.split()[1] for line in lines if not line.startswith("#")}
        pinned[lines[0].removeprefix("# ")] = names
    used = {str(node) for triple in graph for node in triple if isinstance(node, URIRef)}
    return sorted(
        iri
        for iri in used
        for namespace, names in pinned.items()
        if iri.startswith(namespace)
        and iri != namespace
        and iri.removeprefix(namespace) not in names
    )


def test_every_term_the_vocabulary_borrows_is_one_its_vocabulary_describes() -> None:
    # The scheme describes the LGPD in DPV's and SKOS's terms, with DPV's Brazil, all
    # checked offline against their pins; the misspelled jurisdiction is the control.
    assert _undescribed(_graph()) == []
    misspelled = ev.render().replace("loc:BR ", "loc:BRA ")
    assert _undescribed(_graph(misspelled)) == ["https://w3id.org/dpv/loc#BRA"]


@pytest.mark.parametrize(
    ("term", "label"),
    [
        ("dataQualityScore", "data quality score"),
        ("ControlPlaneEvent", "control plane event"),
    ],
)
def test_a_label_is_the_term_in_words(term: str, label: str) -> None:
    assert ev.label(term) == label
