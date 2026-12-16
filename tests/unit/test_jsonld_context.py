"""The JSON-LD context declares every key a native payload carries (#107, no I/O).

``?profile=jsonld`` turns the native JSON into RDF by adding ``@context``, ``@id`` and
``@type``, and nothing else. That is only lossless if the context declares every key the
payload carries: a JSON-LD processor silently drops an undeclared key. The metadata
models are walked rather than listed, so a field added later fails here, not in a
harvester. A key is not enough: what each code expands to is checked too (#198).
"""

from __future__ import annotations

import json
import types
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, Union, get_args, get_origin

import pytest
from pydantic import BaseModel
from pyld import jsonld
from rdflib import Graph, URIRef
from rdflib.term import Node

from datamesh.adapters.standards.dcat import annotate, base_data_dataset
from datamesh.adapters.standards.identity import base_data_version_uri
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
    Provenance,
    SensitivityLevel,
    TechnicalMetadata,
    UpdateFrequency,
)

AT = datetime(2026, 3, 1, 8, 0, tzinfo=UTC)
BASE = "http://catalog.test"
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
    declared = set(json_ld_context(BASE))
    carried = _keys(BaseDataMetadata) | _keys(DataProductMetadata) | PAYLOAD_KEYS
    assert sorted(carried - declared) == []


# rdflib's JSON-LD parser warns about its own internals.
parses_json_ld = pytest.mark.filterwarnings(
    "ignore:ConjunctiveGraph is deprecated:DeprecationWarning"
)


def _rdflib(document: dict[str, Any]) -> Graph:
    # A plain Graph, as a harvester would use: statements outside the default graph would
    # be invisible to it. The base is the document's own address, as when it is fetched.
    return Graph().parse(
        data=json.dumps(document), format="json-ld", publicID=document["@id"]
    )


def _pyld(document: dict[str, Any]) -> Graph:
    options = {"format": "application/n-quads", "base": document["@id"]}
    return Graph().parse(data=jsonld.to_rdf(document, options), format="nt")


#: Two processors, because one is not enough: rdflib reads a value's type from outside the
#: property's own context, and PyLD, which follows the JSON-LD 1.1 algorithms, from inside
#: it. A context that rdflib alone accepted published the theme as text (#198).
both_processors = pytest.mark.parametrize("read", [_rdflib, _pyld])
Reader = Callable[[dict[str, Any]], Graph]


def _record(
    *,
    domain: str = "economic_indicators",
    sensitivity: SensitivityLevel = SensitivityLevel.INTERNAL,
    frequency: UpdateFrequency = "monthly",
    law: ApplicableLaw = "lgpd",
) -> BaseDataMetadata:
    return BaseDataMetadata(
        technical=TechnicalMetadata(source_system="csv", storage_format="CSV"),
        operational=OperationalMetadata(update_frequency=frequency),
        business=BusinessMetadata(domain=domain, description="Production."),
        governance=GovernanceMetadata(
            owner_domain="economy", sensitivity_level=sensitivity, applicable_laws=[law]
        ),
        provenance=Provenance(
            extraction_timestamp=AT,
            reference_period="2026-01",
            raw_data_pointer="file:///data/production.csv",
        ),
    )


def _annotated(metadata: BaseDataMetadata) -> dict[str, Any]:
    return annotate(
        {
            "base_data_id": I,
            "reference_period": "2026-01",
            "version": 1,
            "value": 1.5,
            "metadata": metadata.model_dump(mode="json"),
            "created_at": AT.isoformat(),
        },
        base=BASE,
        resource_uri=base_data_version_uri(BASE, I, "2026-01", 1),
        types=["dcat:Dataset"],
    )


def _projected(metadata: BaseDataMetadata) -> dict[str, Any]:
    return base_data_dataset(
        base=BASE,
        base_data_id=I,
        version=1,
        value=1.5,
        reference_period="2026-01",
        created_at=AT,
        metadata=metadata,
    )


def _objects(graph: Graph, predicate: str) -> set[Node]:
    return set(graph.objects(None, URIRef(predicate)))


THEME = "http://www.w3.org/ns/dcat#theme"
RIGHTS = "http://purl.org/dc/terms/accessRights"
FREQUENCY = "http://purl.org/dc/terms/accrualPeriodicity"
LAW = "https://w3id.org/dpv#hasApplicableLaw"


@parses_json_ld
@both_processors
@pytest.mark.parametrize(
    ("predicate", "metadata"),
    [
        *((FREQUENCY, _record(frequency=code)) for code in get_args(UpdateFrequency)),
        *((RIGHTS, _record(sensitivity=code)) for code in SensitivityLevel),
        *((LAW, _record(law=code)) for code in ("lgpd", "not_applicable")),
        # A domain is free text, so it may be spelled like a key or a code of the context.
        *(
            (THEME, _record(domain=name))
            for name in ("economic_indicators", "business", "public", "daily")
        ),
    ],
)
def test_a_code_expands_to_the_concept_its_dcat_projection_publishes(
    read: Reader, predicate: str, metadata: BaseDataMetadata
) -> None:
    stated = _objects(read(_annotated(metadata)), predicate)
    assert len(stated) == 1
    assert all(isinstance(value, URIRef) for value in stated)
    assert stated == _objects(read(_projected(metadata)), predicate)


@parses_json_ld
@both_processors
def test_no_iri_of_an_annotated_record_is_relative_to_the_document(read: Reader) -> None:
    # What resolves against the document's address is an IRI nobody defines, and it
    # changes when the document moves.
    document = _annotated(_record())
    folder = document["@id"].rpartition("/")[0]
    iris = {str(term) for triple in read(document) for term in triple if _is_iri(term)}
    assert {iri for iri in iris if iri.startswith(folder)} == {document["@id"]}


def _is_iri(term: Node) -> bool:
    return isinstance(term, URIRef)


#: What the two documents of one version still state differently: the record has the text
#: it stores, where DCAT has a resource, or a version number typed as a string (#221).
STATED_AS_TEXT = {
    "http://purl.org/dc/terms/conformsTo",
    "http://purl.org/dc/terms/publisher",
    "http://purl.org/dc/terms/temporal",
    "http://www.w3.org/ns/dcat#mediaType",
    "http://www.w3.org/ns/dcat#version",
}


@parses_json_ld
@both_processors
def test_what_both_documents_of_a_version_state_is_the_same_but_for_five_members(
    read: Reader,
) -> None:
    annotated, projected = read(_annotated(_record())), read(_projected(_record()))
    shared = {str(p) for p in annotated.predicates()} & {
        str(p) for p in projected.predicates()
    }
    assert {THEME, RIGHTS, FREQUENCY, LAW} <= shared
    assert {
        predicate
        for predicate in shared
        if not _objects(annotated, predicate) <= _objects(projected, predicate)
    } == STATED_AS_TEXT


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
        base=BASE,
        resource_uri=f"{BASE}/data-products/monthly_gdp/periods/2026-01/versions/2",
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
