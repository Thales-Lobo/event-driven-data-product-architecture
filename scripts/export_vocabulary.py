#!/usr/bin/env python3
"""Export the platform's ``edp:`` vocabulary as Turtle, or check it (#155, ADR 0006).

The namespace ``https://w3id.org/event-driven-data-product-architecture/vocab#``
resolves to ``docs/vocab.ttl``, deployed to GitHub Pages. The document is generated from
the constants that mint the IRIs (``datamesh.adapters.standards.namespaces``), so what an
IRI resolves to cannot drift from the code that mints it.

Without ``--check``, writes ``docs/vocab.ttl``. With ``--check``, fails when the
committed document is not exactly what the code mints. The unit suite runs the same
comparison (``tests/unit/test_vocabulary.py``).
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from datamesh.adapters.standards.namespaces import (
    DCT,
    DPV,
    DPV_LOC,
    DQV,
    EDP,
    EDP_CLASSES,
    EDP_DEFINITIONS,
    EDP_INDIVIDUALS,
    EDP_PROPERTIES,
    EDP_SCHEMES,
    FOAF,
    LAWS,
    LDQD,
    METRIC_DIMENSIONS,
    SKOS,
)

PATH = "docs/vocab.ttl"
#: The ontology's own IRI: the hash namespace without its ``#``.
ONTOLOGY = EDP.removesuffix("#")
REPOSITORY = "https://github.com/Thales-Lobo/event-driven-data-product-architecture"
TITLE = "Event-Driven Data Product Architecture vocabulary"

_PREFIXES = {
    "dct": DCT,
    "dpv": DPV,
    "dqv": DQV,
    "edp": EDP,
    "foaf": FOAF,
    "ldqd": LDQD,
    "loc": DPV_LOC,
    "owl": "http://www.w3.org/2002/07/owl#",
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
    "skos": SKOS,
}


def _literal(text: str, language: str | None = "en") -> str:
    escaped = text.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"' + (f"@{language}" if language else "")


def _compact(iri: str) -> str:
    """``http://www.w3.org/ns/dqv#Metric`` -> ``dqv:Metric``, if a prefix is declared."""
    for name, namespace in _PREFIXES.items():
        if iri.startswith(namespace):
            return f"{name}:{iri.removeprefix(namespace)}"
    return f"<{iri}>"


def label(term: str) -> str:
    """``dataQualityScore`` -> ``data quality score``."""
    return re.sub(r"(?<!^)(?=[A-Z])", " ", term).lower()


def _term(term: str, kind: str) -> str:
    dimension = METRIC_DIMENSIONS.get(term)
    concepts = ", ".join(_compact(iri) for iri in EDP_SCHEMES.get(term, ()))
    return (
        f"edp:{term} a {kind} ;\n"
        + (f"    dqv:inDimension {_compact(dimension)} ;\n" if dimension else "")
        + (f"    skos:hasTopConcept {concepts} ;\n" if concepts else "")
        + f"    rdfs:label {_literal(label(term))} ;\n"
        f"    rdfs:comment {_literal(EDP_DEFINITIONS[term])} ;\n"
        f"    rdfs:isDefinedBy <{ONTOLOGY}> .\n"
    )


def render() -> str:
    """The vocabulary document, deterministically: prefixes, ontology, then terms."""
    kinds = [
        *((term, "rdfs:Class") for term in sorted(EDP_CLASSES)),
        *((term, "rdf:Property") for term in sorted(EDP_PROPERTIES)),
        *((term, _compact(EDP_INDIVIDUALS[term])) for term in sorted(EDP_INDIVIDUALS)),
        *((term, "skos:ConceptScheme") for term in sorted(EDP_SCHEMES)),
    ]
    prefixes = "".join(f"@prefix {name}: <{iri}> .\n" for name, iri in _PREFIXES.items())
    ontology = (
        f"<{ONTOLOGY}> a owl:Ontology ;\n"
        f"    dct:title {_literal(TITLE)} ;\n"
        "    dct:description "
        + _literal(
            "The terms the platform mints where no standard has one. Every other term"
            " it publishes comes from a standard vocabulary, such as DCAT 3, DCMI"
            " Metadata Terms or PROV-O."
        )
        + " ;\n"
        f"    rdfs:seeAlso <{REPOSITORY}/blob/main/docs/METADATA_STANDARDS.md> .\n"
    )
    return "\n".join(
        [
            prefixes,
            ontology,
            *(_term(term, kind) for term, kind in kinds),
            *(_law(iri) for iri in sorted(LAWS)),
        ]
    )


def _law(iri: str) -> str:
    """A law the scheme names that no vocabulary describes: DPV has no Brazilian law."""
    law = LAWS[iri]
    [scheme] = [name for name, concepts in EDP_SCHEMES.items() if iri in concepts]
    return (
        f"<{iri}> a dpv:Law, skos:Concept ;\n"
        f"    skos:prefLabel {_literal(law.title, law.language)} ;\n"
        f"    skos:notation {_literal(law.notation, None)} ;\n"
        f"    dpv:hasJurisdiction {_compact(law.jurisdiction)} ;\n"
        f"    foaf:page <{law.page}> ;\n"
        f"    skos:topConceptOf edp:{scheme} .\n"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="check, write nothing")
    args = parser.parse_args(argv)
    path = Path(__file__).resolve().parents[1] / PATH
    if args.check:
        if not path.exists() or path.read_text() != render():
            print(
                f"{PATH}: not what namespaces.py mints. Run scripts/export_vocabulary.py."
            )
            return 1
        print(f"{PATH} is current")
        return 0
    path.write_text(render())
    print(f"wrote {PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
