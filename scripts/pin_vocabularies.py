#!/usr/bin/env python3
"""Pin the terms of every vocabulary the standards projections publish (#123).

``tests/unit/test_projections.py`` checks that every predicate and class the projections
publish is a term its vocabulary defines, without network access, against the lists this
script writes to ``tests/unit/vocabularies/``. Each list is every IRI in the vocabulary's
namespace that its published RDF says something about, with the kind the RDF declares
for it (a class, a property, or something else: an individual, say), the source URL and
the SHA-256 of what was read, so a pin can be traced to the exact document.

Rerun it to re-pin (a new DCAT or schema.org release, say) and review the diff: a term
that disappears is one a projection may still publish. Name prefixes to pin only those,
when a vocabulary is added.

    uv run python scripts/pin_vocabularies.py [prefix ...]
"""

from __future__ import annotations

import hashlib
import sys
import urllib.request
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from rdflib import OWL, RDF, RDFS, Graph, URIRef

from datamesh.adapters.standards.namespaces import (
    DCAT,
    DCT,
    DPV,
    DPV_LOC,
    DQV,
    FOAF,
    LDQD,
    ODRL,
    PROV,
    PROVONE,
    QB,
    SCHEMA,
    SDMX_DIMENSION,
    SDMX_MEASURE,
    SKOS,
)

OUT = Path(__file__).resolve().parents[1] / "tests" / "unit" / "vocabularies"

#: What makes a term a class, and what makes it a property: its declared type, or a
#: statement whose domain RDFS or OWL fixes. DCAT 3, for one, declares dcat:seriesMember
#: only as the owl:inverseOf dcat:inSeries, which makes it an object property.
CLASS_TYPES = frozenset({RDFS.Class, OWL.Class, RDFS.Datatype})
PROPERTY_TYPES = frozenset(
    {RDF.Property, OWL.ObjectProperty, OWL.DatatypeProperty, OWL.AnnotationProperty}
)
CLASS_PREDICATES = frozenset({RDFS.subClassOf, OWL.equivalentClass})
PROPERTY_PREDICATES = frozenset(
    {RDFS.subPropertyOf, RDFS.domain, RDFS.range, OWL.inverseOf, OWL.equivalentProperty}
)


@dataclass(frozen=True)
class Vocabulary:
    prefix: str
    namespace: str
    url: str  # where the namespace's maintainer publishes its RDF
    format: str  # rdflib's parser name


VOCABULARIES = [
    Vocabulary("dcat", DCAT, "https://www.w3.org/ns/dcat3.ttl", "turtle"),
    Vocabulary(
        "dct",
        DCT,
        "https://www.dublincore.org/specifications/dublin-core/dcmi-terms/dublin_core_terms.ttl",
        "turtle",
    ),
    # The namespace document: PROV-O, and the terms of PROV-AQ (prov:has_provenance)
    # and the PROV notes, which share the namespace.
    Vocabulary("prov", PROV, "https://www.w3.org/ns/prov.ttl", "turtle"),
    Vocabulary("dqv", DQV, "https://www.w3.org/ns/dqv.ttl", "turtle"),
    # DQV's dimensions: what the completeness metric names with dqv:inDimension.
    Vocabulary("ldqd", LDQD, "https://www.w3.org/2016/05/ldqd.ttl", "turtle"),
    Vocabulary("odrl", ODRL, "https://www.w3.org/ns/odrl/2/ODRL22.ttl", "turtle"),
    Vocabulary("foaf", FOAF, "https://xmlns.com/foaf/spec/index.rdf", "xml"),
    Vocabulary("skos", SKOS, "https://www.w3.org/2009/08/skos-reference/skos.rdf", "xml"),
    Vocabulary(
        "provone", PROVONE, "https://purl.dataone.org/provone/2015/01/15/ontology", "xml"
    ),
    # The statistical projection (ADR 0009): the Data Cube vocabulary and the SDMX-RDF
    # concepts, where their namespaces resolve.
    Vocabulary("qb", QB, "http://purl.org/linked-data/cube", "turtle"),
    Vocabulary(
        "sdmx-dimension",
        SDMX_DIMENSION,
        "http://purl.org/linked-data/sdmx/2009/dimension",
        "turtle",
    ),
    Vocabulary(
        "sdmx-measure",
        SDMX_MEASURE,
        "http://purl.org/linked-data/sdmx/2009/measure",
        "turtle",
    ),
    # Applicable laws (ADR 0010): DPV 2.3's core and its locations, at the release tag,
    # since w3id.org/dpv serves the HTML specification, not the Turtle.
    Vocabulary(
        "dpv",
        DPV,
        "https://raw.githubusercontent.com/w3c-cg/dpv/dpv-2.3/2.3/dpv/dpv.ttl",
        "turtle",
    ),
    Vocabulary(
        "loc",
        DPV_LOC,
        "https://raw.githubusercontent.com/w3c-cg/dpv/dpv-2.3/2.3/loc/loc.ttl",
        "turtle",
    ),
    Vocabulary(
        "schema",
        SCHEMA,
        "https://schema.org/version/latest/schemaorg-current-https.ttl",
        "turtle",
    ),
]


def _fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "pin-vocabularies"})
    with urllib.request.urlopen(request, timeout=60) as response:
        body: bytes = response.read()
    return body


def _kind(graph: Graph, term: URIRef) -> str:
    types = set(graph.objects(term, RDF.type))
    predicates = set(graph.predicates(term))
    if types & CLASS_TYPES or predicates & CLASS_PREDICATES:
        return "class"
    if (
        types & PROPERTY_TYPES
        or predicates & PROPERTY_PREDICATES
        or (None, OWL.inverseOf, term) in graph
    ):
        return "property"
    return "other"


def terms(vocabulary: Vocabulary, body: bytes) -> list[str]:
    """``<kind> <local name>`` for every IRI in the namespace that the RDF describes."""
    graph = Graph().parse(data=body, format=vocabulary.format)
    described = {
        subject
        for subject in graph.subjects()
        if isinstance(subject, URIRef)
        and str(subject).startswith(vocabulary.namespace)
        and str(subject) != vocabulary.namespace
    }
    return sorted(
        f"{_kind(graph, term)} {str(term).removeprefix(vocabulary.namespace)}"
        for term in described
    )


def main(argv: list[str] | None = None) -> int:
    wanted = set(sys.argv[1:] if argv is None else argv)
    OUT.mkdir(parents=True, exist_ok=True)
    today = datetime.now(UTC).date().isoformat()
    for vocabulary in VOCABULARIES:
        if wanted and vocabulary.prefix not in wanted:
            continue
        body = _fetch(vocabulary.url)
        names = terms(vocabulary, body)
        header = [
            vocabulary.namespace,
            f"Source: {vocabulary.url}",
            f"SHA-256: {hashlib.sha256(body).hexdigest()}",
            f"Pinned: {today} by scripts/pin_vocabularies.py; do not edit by hand.",
        ]
        lines = [f"# {line}" for line in header] + names
        text = "\n".join(lines) + "\n"
        (OUT / f"{vocabulary.prefix}.txt").write_text(text, encoding="utf-8")
        print(f"{vocabulary.prefix}: {len(names)} terms")
    return 0


if __name__ == "__main__":
    sys.exit(main())
