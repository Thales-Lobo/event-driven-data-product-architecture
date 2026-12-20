"""Each published model and its schema accept the same documents (ADR 0013, #237).

The model is the platform's validator, and the schema its published contract. Each
valid example below is mutated member by member, and each mutant is judged by the model,
in both the modes it is read in, and by the published schema with no format assertion,
as a standard validator reads it. The two must agree, except where the model rejects a
document for a rule that JSON Schema cannot express and the schema states instead, under
``x-edp-unexpressedRules`` (#238). Such a disagreement is excused by the schema's own
statement, read from the published document: the model's errors are all the root's,
and the mutant differs from the example only at members the stated rule relates. One
document per stated rule shows that the schema really cannot express it.

The corpus samples documents: it shows agreement on these mutants, not on every
document. Every member of an example is mutated, and a test fails when a published
member has no example, so a new member gets cases of its own.
"""

from __future__ import annotations

import calendar
import copy
import json
import re
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from typing import Any

import pytest
from jsonschema import Draft202012Validator
from pydantic import BaseModel, ValidationError

from datamesh.adapters.standards import cloudevents
from datamesh.adapters.standards.json_schema import EVENT_ATTRIBUTES, SCHEMAS
from datamesh.adapters.standards.namespaces import EDP
from datamesh.adapters.standards.schema_rules import KEYWORD
from datamesh.domain.events import BaseDataUpdatedEvent
from datamesh.domain.metadata import Provenance
from datamesh.domain.scalars import TIMESTAMP_PATTERN

AT = "2026-02-01T08:00:00Z"

#: One valid document per published schema, with every optional member set, so that
#: every member is mutated.
EXAMPLES: dict[str, dict[str, Any]] = {
    "IngestionPayload": {
        "base_data_id": "base_industrial_production",
        "value": 101.5,
        "reference_period": "2026-01",
        "raw_data_pointer": "file:///data/industrial_production.csv",
        "update_frequency": "monthly",
        "technical": {
            "source_system": "FIESP_Inbound_API",
            "storage_format": "csv",
            "compression": "gzip",
            "schema_version": "1.0",
        },
        "business": {
            "domain": "industry",
            "description": "An index.",
            "semantic_tags": ["x"],
        },
        "governance": {
            "owner_domain": "economic_indicators",
            "sensitivity_level": "public",
            "access_control": "open",
            "applicable_laws": ["lgpd"],
        },
    },
    "BaseDataMetadata": {
        "technical": {
            "source_system": "FIESP_Inbound_API",
            "storage_format": "csv",
            "compression": None,
            "schema_version": "1.0",
        },
        "operational": {
            "update_frequency": "monthly",
            "last_refresh": AT,
            "data_quality_score": 99.0,
            "quality_status": "validated",
        },
        "business": {
            "domain": "industry",
            "description": "An index.",
            "semantic_tags": [],
        },
        "governance": {
            "owner_domain": "economic_indicators",
            "sensitivity_level": "restricted",
            "access_control": "restricted_internal",
            "applicable_laws": ["lgpd"],
        },
        "provenance": {
            "extraction_timestamp": AT,
            "reference_period": "2026-01",
            "raw_data_pointer": "file:///data/industrial_production.csv",
        },
    },
    "DataProductMetadata": {
        "technical": {
            "source_system": "orchestrator",
            "storage_format": "parquet",
            "compression": "snappy",
            "schema_version": "2.0",
        },
        "operational": {
            "update_frequency": "monthly",
            "last_refresh": AT,
            "data_quality_score": 100,
            "quality_status": "pending",
        },
        "business": {
            "domain": "macro",
            "description": "Monthly GDP.",
            "semantic_tags": ["gdp"],
        },
        "governance": {
            "owner_domain": "economic_indicators",
            "sensitivity_level": "public",
            "access_control": "open",
            "applicable_laws": ["not_applicable"],
        },
        "reference_period": "2026-01",
        "composition_lineage": [
            {
                "base_data_id": "base_industrial_production",
                "reference_period": "2026-01",
                "version": 2,
                "timestamp_used": AT,
                "applicable_laws": ["lgpd"],
            }
        ],
        "laws_not_inherited": [{"law": "lgpd", "reason": "an aggregate names no person"}],
        "rule_id": "calc_gdp_weighted_avg",
        "rule_version": "v2.1",
        "triggered_by": "base_industrial_production",
        "triggered_by_version": 2,
    },
    "BaseDataUpdated": {
        "base_data_id": "base_industrial_production",
        "reference_period": "2026-01",
        "version": 1,
    },
    "DataProductRecalculated": {
        "product_id": "monthly_gdp",
        "reference_period": "2026-01",
        "version": 1,
    },
}

#: What each member is replaced with. Each value probes a place where a model and a
#: schema can differ: a coercible wrong type, an integral float, a bound, another period,
#: and timestamps in each form inside and outside the profile.
REPLACEMENTS: tuple[Any, ...] = (
    "5",
    True,
    5,
    5.0,
    5.5,
    -1,
    150,
    None,
    "",
    "2025-12",
    [],
    {},
    "2026-01-31T12:00:00Z",
    "2026-01-31t12:00:00z",
    "2026-01-31T12:00:00.123456+05:30",
    "2024-02-29T00:00:00-03:00",
    "2026-01-31 12:00:00Z",
    "2026-01-31T12:00Z",
    "2026-01-31T12:00:00",
    "2026-01-31",
    "2026-02-30T12:00:00Z",
    "2100-02-29T12:00:00Z",
    "2026-12-31T23:59:60Z",
    "0000-01-01T00:00:00Z",
    "2026-01-31T12:00:00.1234567Z",
    "2026-01-31T12:00:00+24:00",
    "2026-01-31T12:00:00,5Z",
    "yesterday",
    1767225600,
)

#: For each rule a schema states, a document that breaks only that rule, by its schema's
#: name and the members it changes in that schema's example.
BREAKS: dict[str, tuple[str, dict[tuple[Any, ...], Any]]] = {
    f"{EDP}alignedLineage": (
        "DataProductMetadata",
        {("composition_lineage", 0, "reference_period"): "2025-12"},
    ),
}


def _errors(name: str, document: Any) -> list[tuple[Any, ...]] | None:
    """Where the model rejects a document, in python mode on parsed JSON and in JSON
    mode alike: None if it accepts the document."""
    schema = SCHEMAS[name]
    model: type[BaseModel] = schema.model
    if schema.event_data and isinstance(document, dict):
        # The event's own attributes travel in the envelope, not in the data.
        document = {**document, "occurred_at": AT}
    text = json.dumps(document)
    verdicts: list[list[tuple[Any, ...]] | None] = []
    modes: tuple[Callable[[], BaseModel], ...] = (
        lambda: model.model_validate(json.loads(text)),
        lambda: model.model_validate_json(text),
    )
    for validate in modes:
        try:
            validate()
            verdicts.append(None)
        except ValidationError as error:
            verdicts.append(sorted(tuple(each["loc"]) for each in error.errors()))
    assert verdicts[0] == verdicts[1], f"{name}: python and JSON modes differ on {text}"
    return verdicts[0]


def _model_accepts(name: str, document: Any) -> bool:
    return _errors(name, document) is None


def _differences(a: Any, b: Any, path: tuple[Any, ...] = ()) -> Iterator[tuple[Any, ...]]:
    """The instance locations at which two JSON documents differ."""
    if isinstance(a, dict) and isinstance(b, dict):
        for key in sorted(a.keys() | b.keys()):
            if key not in a or key not in b:
                yield (*path, key)
            else:
                yield from _differences(a[key], b[key], (*path, key))
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for index, (x, y) in enumerate(zip(a, b, strict=True)):
            yield from _differences(x, y, (*path, index))
    elif type(a) is not type(b) or a != b:
        yield path


def _locations(
    schema: dict[str, Any], path: tuple[Any, ...], node: Any = None, at: str = "#"
) -> set[str]:
    """The schema locations an instance location may be validated at: each subschema
    reached by ``properties`` and ``items``, through ``$ref`` and each ``anyOf`` branch.
    A location under a ``$ref`` is the referenced definition's, as ``relates`` names it.
    """
    node = schema if node is None else node
    if not isinstance(node, dict):
        return set()
    if isinstance(reference := node.get("$ref"), str) and reference.startswith("#/"):
        target: Any = schema
        for token in reference[2:].split("/"):
            target = target[token]
        return _locations(schema, path, target, reference)
    found: set[str] = set()
    for index, branch in enumerate(node.get("anyOf", [])):
        found |= _locations(schema, path, branch, f"{at}/anyOf/{index}")
    if not path:
        return found | {at}
    head, rest = path[0], path[1:]
    if isinstance(head, str) and head in node.get("properties", {}):
        found |= _locations(
            schema, rest, node["properties"][head], f"{at}/properties/{head}"
        )
    if isinstance(head, int) and isinstance(node.get("items"), dict):
        found |= _locations(schema, rest, node["items"], f"{at}/items")
    return found


def _excused(schema: dict[str, Any], example: Any, mutant: Any, name: str) -> bool:
    """Whether the schema's own statement accounts for the model rejecting a document
    that the schema accepts: a stated rule relates every member that changed, and the
    model's errors are all the root's, where the stated rules are checked."""
    relates = {pointer for rule in schema.get(KEYWORD, []) for pointer in rule["relates"]}
    changed = list(_differences(example, mutant))
    errors = _errors(name, mutant)
    return (
        errors is not None
        and set(errors) == {()}
        and bool(changed)
        and all(_locations(schema, path) & relates for path in changed)
    )


def _mutants(document: Any, path: tuple[Any, ...] = ()) -> Iterator[tuple[str, Any]]:
    """Every replacement of every member, every member removed, an unknown one added."""
    if isinstance(document, dict):
        mutant = copy.deepcopy(document)
        mutant["not_a_member"] = 1
        yield f"{path}+unknown", mutant
        children: list[tuple[Any, Any]] = list(document.items())
    elif isinstance(document, list):
        children = list(enumerate(document))
    else:
        return
    for key, value in children:
        if isinstance(document, dict):
            removed = copy.deepcopy(document)
            del removed[key]
            yield f"{(*path, key)}-removed", removed
        for replacement in REPLACEMENTS:
            replaced = copy.deepcopy(document)
            replaced[key] = replacement
            yield f"{(*path, key)}={replacement!r}", replaced
        for label, inner in _mutants(value, (*path, key)):
            whole = copy.deepcopy(document)
            whole[key] = inner
            yield label, whole


def test_every_published_schema_has_an_example() -> None:
    assert set(EXAMPLES) == set(SCHEMAS)


def _names(node: Any) -> Iterator[str]:
    if isinstance(node, dict):
        yield from node.get("properties", {})
        for value in node.values():
            yield from _names(value)
    elif isinstance(node, list):
        for value in node:
            yield from _names(value)


def _keys(node: Any) -> Iterator[str]:
    if isinstance(node, dict):
        yield from node
        for value in node.values():
            yield from _keys(value)
    elif isinstance(node, list):
        for value in node:
            yield from _keys(value)


@pytest.mark.parametrize("name", sorted(SCHEMAS))
def test_every_member_of_a_schema_is_in_its_example(name: str) -> None:
    attributes = set(EVENT_ATTRIBUTES) if SCHEMAS[name].event_data else set()
    missing = (
        set(_names(SCHEMAS[name].export())) - set(_keys(EXAMPLES[name])) - attributes
    )
    assert missing == set(), (
        f"{name}: give the example these members, so they are mutated"
    )


@pytest.mark.parametrize("name", sorted(SCHEMAS))
def test_the_model_and_its_schema_agree_on_every_mutant(name: str) -> None:
    published = SCHEMAS[name].export()
    validator = Draft202012Validator(published)
    example = EXAMPLES[name]
    assert _model_accepts(name, example) and validator.is_valid(example)
    disagreements = []
    for label, mutant in _mutants(example):
        model, schema = _model_accepts(name, mutant), validator.is_valid(mutant)
        if model == schema:
            continue
        if not model and schema and _excused(published, example, mutant, name):
            continue  # a rule the schema states it cannot express
        disagreements.append(f"{label}: model {model}, schema {schema}")
    assert disagreements == []


def _stated() -> list[tuple[str, str]]:
    return [
        (name, rule["rule"])
        for name in sorted(SCHEMAS)
        for rule in SCHEMAS[name].export().get(KEYWORD, [])
    ]


def _broken(name: str, changes: dict[tuple[Any, ...], Any]) -> dict[str, Any]:
    document = copy.deepcopy(EXAMPLES[name])
    for path, value in changes.items():
        parent: Any = document
        for key in path[:-1]:
            parent = parent[key]
        parent[path[-1]] = value
    return document


def test_every_stated_rule_has_a_document_that_breaks_it() -> None:
    assert {rule for _, rule in _stated()} == set(BREAKS)


@pytest.mark.parametrize(("name", "rule"), _stated())
def test_each_stated_rule_is_one_the_schema_cannot_express(name: str, rule: str) -> None:
    # A rule the schema could express would be rejected by it here, and fail the test.
    assert BREAKS[rule][0] == name
    schema = SCHEMAS[name].export()
    broken = _broken(name, BREAKS[rule][1])
    assert not _model_accepts(name, broken)
    assert Draft202012Validator(schema).is_valid(broken)
    assert _excused(schema, EXAMPLES[name], broken, name)


def test_a_disagreement_elsewhere_is_not_excused() -> None:
    # The negative control: the model rejects each of these, and a stated rule accounts
    # for none of them.
    name = "DataProductMetadata"
    schema = SCHEMAS[name].export()
    broken = _broken(name, BREAKS[f"{EDP}alignedLineage"][1])
    elsewhere = _broken(name, {("rule_id",): "another_rule"})
    elsewhere["composition_lineage"] = broken["composition_lineage"]
    assert _excused(schema, EXAMPLES[name], broken, name)
    assert not _excused(schema, EXAMPLES[name], elsewhere, name)
    assert not _excused({**schema, KEYWORD: []}, EXAMPLES[name], broken, name)
    # Only a related member changed, but the model refuses it as a member, not by a
    # stated rule: its error is the member's, not the root's.
    malformed = _broken(name, {("reference_period",): "2026-13"})
    assert _errors(name, malformed) == [("reference_period",)]
    assert not _excused(schema, EXAMPLES[name], malformed, name)


def test_a_member_is_located_through_its_reference_and_each_branch() -> None:
    schema = SCHEMAS["DataProductMetadata"].export()
    entry = ("composition_lineage", 0, "reference_period")
    assert _locations(schema, entry) == {
        "#/$defs/CompositionLineageEntry/properties/reference_period"
    }
    assert _locations(schema, ("reference_period",)) == {"#/properties/reference_period"}
    assert "#/$defs/TechnicalMetadata/properties/compression/anyOf/0" in _locations(
        schema, ("technical", "compression")
    )
    assert _locations(schema, ("not_a_member",)) == set()


#: JSON Schema 2020-12's keywords, by vocabulary (core, applicator, unevaluated,
#: validation, meta-data, format-annotation, content).
KEYWORDS_2020_12 = frozenset(
    {
        *("$schema", "$id", "$ref", "$anchor", "$dynamicRef", "$dynamicAnchor"),
        *("$vocabulary", "$comment", "$defs"),
        *("prefixItems", "items", "contains", "additionalProperties", "properties"),
        *("patternProperties", "dependentSchemas", "propertyNames", "if", "then", "else"),
        *("allOf", "anyOf", "oneOf", "not", "unevaluatedItems", "unevaluatedProperties"),
        *(
            "type",
            "enum",
            "const",
            "multipleOf",
            "maximum",
            "exclusiveMaximum",
            "minimum",
        ),
        *(
            "exclusiveMinimum",
            "maxLength",
            "minLength",
            "pattern",
            "maxItems",
            "minItems",
        ),
        *("uniqueItems", "maxContains", "minContains", "maxProperties", "minProperties"),
        *("required", "dependentRequired"),
        *("title", "description", "default", "deprecated", "readOnly", "writeOnly"),
        *("examples", "format", "contentEncoding", "contentMediaType", "contentSchema"),
    }
)
_SCHEMA_MAPS = ("properties", "patternProperties", "$defs", "dependentSchemas")
_SCHEMA_LISTS = ("allOf", "anyOf", "oneOf", "prefixItems")
_SCHEMA_VALUES = (
    *("items", "contains", "additionalProperties", "propertyNames", "if", "then", "else"),
    *("not", "unevaluatedItems", "unevaluatedProperties", "contentSchema"),
)


def _keywords(schema: Any, at: str = "#") -> Iterator[tuple[str, str]]:
    """Each keyword of a schema and of its subschemas, never a value's keys."""
    if not isinstance(schema, dict):
        return
    for keyword, value in schema.items():
        yield at, keyword
        if keyword in _SCHEMA_MAPS:
            for key, sub in value.items():
                yield from _keywords(sub, f"{at}/{keyword}/{key}")
        elif keyword in _SCHEMA_LISTS:
            for index, sub in enumerate(value):
                yield from _keywords(sub, f"{at}/{keyword}/{index}")
        elif keyword in _SCHEMA_VALUES:
            yield from _keywords(value, f"{at}/{keyword}")


@pytest.mark.parametrize("name", sorted(SCHEMAS))
def test_a_schema_holds_no_keyword_outside_json_schema(name: str) -> None:
    # A constraint pydantic cannot place on the type it guards is exported under its own
    # name, such as `ge`, which no validator knows: the contract would silently drop it.
    # This happened to the quality score's bounds while #237 was written. The one keyword
    # of the project's own is the statement of the rules a schema cannot express, at its
    # root (ADR 0013, decision 5).
    unknown = [
        f"{at}: {keyword}"
        for at, keyword in _keywords(SCHEMAS[name].export())
        if keyword not in KEYWORDS_2020_12 and (at, keyword) != ("#", KEYWORD)
    ]
    assert unknown == []


def test_the_keyword_check_sees_an_unknown_keyword_in_a_subschema() -> None:
    schema = {"properties": {"score": {"anyOf": [{"type": "number", "ge": 0}]}}}
    assert list(_keywords(schema))[-1] == ("#/properties/score/anyOf/0", "ge")


_PATTERN = re.compile(TIMESTAMP_PATTERN)


def test_the_timestamp_pattern_is_the_calendar_from_year_1_to_2400() -> None:
    # The pattern encodes the Gregorian calendar in text; Python's calendar is the oracle.
    wrong = [
        day
        for year in range(1, 2401)
        for month in range(1, 13)
        for day in (
            f"{year:04d}-{month:02d}-{d:02d}T00:00:00Z"
            for d in range(1, 32)
            if bool(_PATTERN.fullmatch(f"{year:04d}-{month:02d}-{d:02d}T00:00:00Z"))
            != (d <= calendar.monthrange(year, month)[1])
        )
    ]
    assert wrong == []
    assert _PATTERN.fullmatch("9999-12-31T23:59:59.999999+14:00")
    assert not _PATTERN.fullmatch("0000-01-01T00:00:00Z")


@pytest.mark.parametrize(
    "moment",
    [
        datetime(2026, 1, 31, 12, tzinfo=UTC),
        datetime(2026, 1, 31, 12, 0, 0, 123456, tzinfo=UTC),
        datetime(1, 1, 1, tzinfo=UTC),
        datetime.now(UTC),
    ],
)
def test_what_the_platform_writes_matches_its_own_pattern(moment: datetime) -> None:
    written = Provenance(
        extraction_timestamp=moment, reference_period="2026-01", raw_data_pointer="x"
    ).model_dump(mode="json")["extraction_timestamp"]
    event = BaseDataUpdatedEvent(
        base_data_id="b", reference_period="2026-01", version=1, occurred_at=moment
    )
    sent = cloudevents.envelope(event, "https://example.org")["time"]
    assert _PATTERN.fullmatch(written) and _PATTERN.fullmatch(sent)


def test_the_envelope_refuses_a_time_outside_the_profile() -> None:
    event = BaseDataUpdatedEvent(
        base_data_id="b",
        reference_period="2026-01",
        version=1,
        occurred_at=datetime.now(UTC),
    )
    message = cloudevents.envelope(event, "https://example.org")
    message["time"] = "2026-01-31 12:00:00"
    with pytest.raises(ValidationError):
        cloudevents.parse(json.dumps(message), BaseDataUpdatedEvent)
