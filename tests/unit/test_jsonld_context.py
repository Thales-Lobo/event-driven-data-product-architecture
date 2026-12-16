"""The JSON-LD context declares every key a native payload carries (#107, no I/O).

``?profile=jsonld`` turns the native JSON into RDF by adding ``@context``, ``@id`` and
``@type``, and nothing else. That is only lossless if the context declares every key the
payload carries: a JSON-LD processor silently drops an undeclared key. The metadata
models are walked rather than listed, so a field added later fails here, not in a
harvester.
"""

from __future__ import annotations

import json
import types
from datetime import UTC, datetime
from typing import Any, Union, get_args, get_origin

import pytest
from pydantic import BaseModel
from rdflib import Graph, URIRef

from datamesh.adapters.standards.dcat import annotate
from datamesh.adapters.standards.namespaces import (
    EDP,
    EVENT_TYPE_PREFIX,
    NAMESPACE,
    PREFIXES,
    json_ld_context,
)
from datamesh.domain.metadata import (
    ApplicableLaw,
    BaseDataMetadata,
    BusinessMetadata,
    CompositionLineageEntry,
    DataProductMetadata,
    GovernanceMetadata,
    LawNotInherited,
    OperationalMetadata,
    TechnicalMetadata,
)

AT = datetime(2026, 3, 1, 8, 0, tzinfo=UTC)
I = "base_industrial_production"  # noqa: E741 - the qualification's symbol

#: The keys the catalog adds around the stored metadata (``catalog/routes.py``).
PAYLOAD_KEYS = {
    "base_data_id",
    "product_id",
    "reference_period",
    "version",
    "value",
    "metadata",
    "composition_lineage",
    "created_at",
}


def _models(annotation: Any) -> list[type[BaseModel]]:
    """The models an annotation refers to, through ``list[...]`` and ``X | None``."""
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return [annotation]
    if get_origin(annotation) in (list, set, tuple, dict, Union, types.UnionType):
        return [m for arg in get_args(annotation) for m in _models(arg)]
    return []


def _keys(model: type[BaseModel]) -> set[str]:
    """Every JSON key a model serializes to, nested models included."""
    keys: set[str] = set()
    for name, field in model.model_fields.items():
        keys.add(field.serialization_alias or field.alias or name)
        for nested in _models(field.annotation):
            keys |= _keys(nested)
    return keys


def test_the_context_declares_every_key_of_the_metadata_and_the_payloads() -> None:
    declared = set(json_ld_context())
    carried = _keys(BaseDataMetadata) | _keys(DataProductMetadata) | PAYLOAD_KEYS
    assert sorted(carried - declared) == []


# A plain Graph, as a harvester would use: statements outside the default graph would be
# invisible to it. rdflib's JSON-LD parser warns about its own internals when it does.
@pytest.mark.filterwarnings("ignore:ConjunctiveGraph is deprecated:DeprecationWarning")
@pytest.mark.parametrize(
    ("law", "iri"),
    [
        ("lgpd", "urn:lex:br:federal:lei:2018-08-14;13709"),
        ("not_applicable", "https://w3id.org/dpv#NotApplicable"),
    ],
)
def test_an_annotated_record_states_each_law_as_the_iri_dcat_publishes(
    law: ApplicableLaw, iri: str
) -> None:
    # Each code is a term of the context, so it expands to the law, not to an IRI
    # relative to the document (as a code under "@type": "@id" would: #198).
    governance = GovernanceMetadata(owner_domain="economy", applicable_laws=[law])
    document = annotate(
        {"metadata": {"governance": governance.model_dump(mode="json")}},
        resource_uri="http://catalog.test/base-data/x/periods/2026-01/versions/1",
        types=["dcat:Dataset"],
    )
    graph = Graph().parse(data=json.dumps(document), format="json-ld")
    stated = {
        str(value)
        for _, predicate, value in graph
        if str(predicate) == "https://w3id.org/dpv#hasApplicableLaw"
    }
    assert stated == {iri}


@pytest.mark.filterwarnings("ignore:ConjunctiveGraph is deprecated:DeprecationWarning")
def test_an_annotated_product_keeps_its_trigger_and_the_law_it_drops_as_rdf() -> None:
    metadata = DataProductMetadata(
        technical=TechnicalMetadata(source_system="internal_orchestrator"),
        operational=OperationalMetadata(),
        business=BusinessMetadata(domain="macro", description="Monthly GDP."),
        governance=GovernanceMetadata(
            owner_domain="economic_indicators", applicable_laws=["not_applicable"]
        ),
        reference_period="2026-01",
        composition_lineage=[
            CompositionLineageEntry(
                base_data_id=I,
                reference_period="2026-01",
                version=2,
                timestamp_used=AT,
                applicable_laws=["lgpd"],
            )
        ],
        laws_not_inherited=[LawNotInherited(law="lgpd", reason="An aggregate.")],
        rule_id="calc_gdp_weighted_avg",
        rule_version="v2.1",
        triggered_by=I,
        triggered_by_version=2,
    )
    document = annotate(
        {"product_id": "monthly_gdp", "metadata": metadata.model_dump(mode="json")},
        resource_uri="http://catalog.test/data-products/monthly_gdp/periods/2026-01/versions/2",
        types=["dcat:Dataset"],
    )
    graph = Graph().parse(data=json.dumps(document), format="json-ld")
    triggers = {
        (str(predicate), str(value))
        for _, predicate, value in graph
        if str(predicate).startswith(f"{EDP}triggeredBy")
    }
    assert triggers == {(f"{EDP}triggeredBy", I), (f"{EDP}triggeredByVersion", "2")}
    (stop,) = graph.objects(None, URIRef("https://w3id.org/dpv#hasApplicability"))
    assert {(str(p), str(o)) for p, o in graph.predicate_objects(stop)} == {
        ("http://purl.org/dc/terms/subject", "urn:lex:br:federal:lei:2018-08-14;13709"),
        ("http://purl.org/dc/terms/description", "An aggregate."),
    }


def test_the_platform_identifiers_are_its_own_and_change_only_on_purpose() -> None:
    # Every document and event already published carries these (ADR 0006), so changing
    # one breaks them all: it happens here, deliberately, or not at all.
    assert NAMESPACE == "https://w3id.org/event-driven-data-product-architecture/"
    assert PREFIXES["edp"] == EDP == f"{NAMESPACE}vocab#"
    assert EVENT_TYPE_PREFIX == "org.w3id.event-driven-data-product-architecture."
