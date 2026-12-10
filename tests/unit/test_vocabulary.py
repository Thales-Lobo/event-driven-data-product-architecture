"""The ``edp:`` vocabulary document is what the code mints (#155, ADR 0006)."""

from __future__ import annotations

from pathlib import Path

import export_vocabulary as ev
import pytest
from rdflib import RDF, RDFS, Graph, Namespace, URIRef
from rdflib.namespace import OWL

from datamesh.adapters.standards.namespaces import (
    DQV,
    EDP,
    EDP_CLASSES,
    EDP_DEFINITIONS,
    EDP_INDIVIDUALS,
    EDP_PROPERTIES,
    FREQUENCY_MAP,
    LDQD,
    METRIC_DIMENSIONS,
)

ROOT = Path(__file__).resolve().parents[2]
VOCAB = Namespace(EDP)


def _graph() -> Graph:
    graph = Graph()
    graph.parse(data=ev.render(), format="turtle")
    return graph


def test_the_committed_vocabulary_is_what_the_code_mints() -> None:
    # The namespace resolves to this file (Pages), so a stale copy would describe terms
    # the platform no longer mints, or miss one it does.
    assert (ROOT / ev.PATH).read_text() == ev.render()


def test_every_term_has_one_kind_and_one_definition() -> None:
    kinds = [EDP_CLASSES, EDP_PROPERTIES, set(EDP_INDIVIDUALS)]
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
    # Every frequency is a concept of the EU table, on_demand included (AS_NEEDED).
    assert not [iri for iri in FREQUENCY_MAP.values() if iri.startswith(EDP)]


@pytest.mark.parametrize(
    ("term", "label"),
    [
        ("dataQualityScore", "data quality score"),
        ("ControlPlaneEvent", "control plane event"),
    ],
)
def test_a_label_is_the_term_in_words(term: str, label: str) -> None:
    assert ev.label(term) == label
