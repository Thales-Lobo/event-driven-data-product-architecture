"""Each published model and its schema accept the same documents (ADR 0013, #237).

The model is the platform's validator, and the schema its published contract. Each
valid example below is mutated member by member, and each mutant is judged by the model,
in both the modes it is read in, and by the published schema with no format assertion,
as a standard validator reads it. The two must agree, except where the model rejects a
document for a rule that JSON Schema cannot express and the schema states instead (#238).
One document per such rule shows that the schema really cannot express it.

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

#: The rules JSON Schema cannot express, each with a test of whether a document breaks
#: it. #238 reads them from the schema's own statement instead.
STATED: dict[str, Callable[[dict[str, Any]], bool]] = {
    "DataProductMetadata": lambda doc: any(
        isinstance(entry, dict)
        and entry.get("reference_period") != doc.get("reference_period")
        for entry in doc.get("composition_lineage") or []
        if isinstance(doc.get("composition_lineage"), list)
    ),
}


def _model_accepts(name: str, document: Any) -> bool:
    """The model's judgement, in python mode on parsed JSON and in JSON mode alike."""
    schema = SCHEMAS[name]
    model: type[BaseModel] = schema.model
    if schema.event_data and isinstance(document, dict):
        # The event's own attributes travel in the envelope, not in the data.
        document = {**document, "occurred_at": AT}
    text = json.dumps(document)
    verdicts = []
    modes: tuple[Callable[[], BaseModel], ...] = (
        lambda: model.model_validate(json.loads(text)),
        lambda: model.model_validate_json(text),
    )
    for validate in modes:
        try:
            validate()
            verdicts.append(True)
        except ValidationError:
            verdicts.append(False)
    assert verdicts[0] == verdicts[1], f"{name}: python and JSON modes differ on {text}"
    return verdicts[0]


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
    validator = Draft202012Validator(SCHEMAS[name].export())
    example = EXAMPLES[name]
    assert _model_accepts(name, example) and validator.is_valid(example)
    disagreements = []
    for label, mutant in _mutants(example):
        model, schema = _model_accepts(name, mutant), validator.is_valid(mutant)
        if model == schema:
            continue
        stated = STATED.get(name)
        if not model and schema and stated is not None and stated(mutant):
            continue  # a rule the schema states it cannot express
        disagreements.append(f"{label}: model {model}, schema {schema}")
    assert disagreements == []


def test_each_stated_rule_is_one_the_schema_cannot_express() -> None:
    # A rule the schema could express would be rejected by it here, and fail the test.
    misaligned = copy.deepcopy(EXAMPLES["DataProductMetadata"])
    misaligned["composition_lineage"][0]["reference_period"] = "2025-12"
    assert STATED["DataProductMetadata"](misaligned)
    assert not _model_accepts("DataProductMetadata", misaligned)
    assert Draft202012Validator(SCHEMAS["DataProductMetadata"].export()).is_valid(
        misaligned
    )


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
    # This happened to the quality score's bounds while #237 was written.
    unknown = [
        f"{at}: {keyword}"
        for at, keyword in _keywords(SCHEMAS[name].export())
        if keyword not in KEYWORDS_2020_12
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
