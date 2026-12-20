"""Every validator of a published model is expressed by its schema or stated in it.

ADR 0013, decisions 2, 5 and 6, and #238. A validator that is neither would let a
schema promise less than its model enforces, silently: F-003's second form. Each check
here has a negative control that shows it can fail (F-004).
"""

from __future__ import annotations

import importlib.util
import textwrap
from collections.abc import Iterator
from pathlib import Path
from typing import Annotated, Any

import pytest
from pydantic import AfterValidator, BaseModel, field_validator

from datamesh.adapters.standards.json_schema import SCHEMAS
from datamesh.adapters.standards.namespaces import (
    EDP,
    EDP_CLASSES,
    EDP_DEFINITIONS,
    EDP_INDIVIDUALS,
)
from datamesh.adapters.standards.schema_rules import (
    EXPRESSED,
    KEYWORD,
    STATED,
    Expressed,
    code_digest,
    stated,
    unclassified,
    validators,
)

NAMES = sorted(SCHEMAS)


@pytest.mark.parametrize("name", NAMES)
def test_every_validator_of_a_published_model_is_classified(name: str) -> None:
    assert unclassified(SCHEMAS[name].model, SCHEMAS[name].left_out) == []


def test_a_validator_nobody_classified_is_found() -> None:
    class Throwaway(BaseModel):
        value: int

        @field_validator("value")
        @classmethod
        def _not_classified(cls, value: int) -> int:
            return value

    assert unclassified(Throwaway) == [f"{Throwaway.__qualname__}._not_classified"]


def _inside_a_list(value: int) -> int:
    return value


def _inside_a_nested_model(value: int) -> int:
    return value


def test_a_validator_inside_a_type_or_a_nested_model_is_found() -> None:
    # Each published model's validators are also reached another way today, so only a
    # model like this one shows that these two paths of the walk work.
    class Inner(BaseModel):
        value: Annotated[int, AfterValidator(_inside_a_nested_model)]

    class Outer(BaseModel):
        values: list[Annotated[int, AfterValidator(_inside_a_list)]]
        inner: Inner | None = None

    assert unclassified(Outer) == ["_inside_a_list", "_inside_a_nested_model"]


def test_a_member_left_out_of_the_schema_is_not_walked() -> None:
    model = SCHEMAS["BaseDataUpdated"].model
    assert "_timestamp" in validators(model)
    assert "_timestamp" not in validators(model, SCHEMAS["BaseDataUpdated"].left_out)


def test_validators_are_found_in_nested_models_and_annotations() -> None:
    # The four expressed validators sit in a nested model, an Annotated alias, a
    # scalar's metadata and the model itself; if the walk missed any, the tests above
    # would pass vacuously for it.
    found = set(validators(SCHEMAS["DataProductMetadata"].model))
    assert set(EXPRESSED) | set(STATED) <= found


def _clauses(node: Any) -> Iterator[tuple[str, Any]]:
    if isinstance(node, dict):
        for keyword, value in node.items():
            yield keyword, value
            yield from _clauses(value)
    elif isinstance(node, list):
        for value in node:
            yield from _clauses(value)


def _expresses(schema: dict[str, Any], clause: Expressed) -> bool:
    return any(
        keyword == clause.keyword and (clause.value is None or value == clause.value)
        for keyword, value in _clauses(schema)
    )


@pytest.mark.parametrize("name", NAMES)
def test_each_expressed_rule_has_its_clause_in_the_schema(name: str) -> None:
    # An event's attributes are left out of its data's schema: the envelope's profile
    # expresses them (tests/unit/test_schema_agreement.py checks its time).
    schema = SCHEMAS[name].export()
    runs = set(validators(SCHEMAS[name].model, SCHEMAS[name].left_out)) & set(EXPRESSED)
    missing = [each for each in sorted(runs) if not _expresses(schema, EXPRESSED[each])]
    assert missing == []


def test_a_missing_clause_is_found() -> None:
    schema = SCHEMAS["DataProductMetadata"].export()
    clause = EXPRESSED["_declared_once"]
    assert _expresses(schema, clause)
    stripped = _strip(schema, clause.keyword)
    assert not _expresses(stripped, clause)


def _strip(node: Any, keyword: str) -> Any:
    if isinstance(node, dict):
        return {k: _strip(v, keyword) for k, v in node.items() if k != keyword}
    if isinstance(node, list):
        return [_strip(v, keyword) for v in node]
    return node


@pytest.mark.parametrize("key", sorted(STATED))
def test_a_stated_rule_is_pinned_to_its_code(key: str) -> None:
    # When this fails, the code that enforces the rule changed. If its behaviour
    # changed, record a new version (the schema's MAJOR moves with it); if it did not,
    # record the new digest under the same version (ADR 0013, decision 6).
    rule = STATED[key]
    assert rule.code[0].__qualname__ == key
    assert code_digest(rule.code) == rule.digest


def _function(directory: Path, name: str, source: str) -> Any:
    path = directory / f"{name}.py"
    path.write_text(textwrap.dedent(source))
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.rule


def test_the_digest_moves_with_the_code_and_not_with_its_words(tmp_path: Path) -> None:
    base = _function(
        tmp_path,
        "base",
        '''
        def rule(a: str, b: str) -> None:
            """The rule."""
            if a != b:
                raise ValueError("misaligned")
        ''',
    )
    reworded = _function(
        tmp_path,
        "reworded",
        '''
        def rule(a: str, b: str) -> None:
            """The rule, in other words,
            and on two lines."""
            # A comment, and another layout.
            if a != b :
                raise ValueError( "misaligned" )
        ''',
    )
    changed = _function(
        tmp_path,
        "changed",
        '''
        def rule(a: str, b: str) -> None:
            """The rule."""
            if a < b:
                raise ValueError("misaligned")
        ''',
    )
    assert code_digest((base,)) == code_digest((reworded,))
    assert code_digest((base,)) != code_digest((changed,))


def _resolves(schema: dict[str, Any], pointer: str) -> bool:
    node: Any = schema
    for token in pointer.removeprefix("#/").split("/"):
        token = token.replace("~1", "/").replace("~0", "~")
        if not isinstance(node, dict) or token not in node:
            return False
        node = node[token]
    return isinstance(node, dict)


@pytest.mark.parametrize("name", NAMES)
def test_the_schema_states_exactly_the_rules_its_model_cannot_express(
    name: str,
) -> None:
    schema = SCHEMAS[name].export()
    rules = stated(SCHEMAS[name].model, SCHEMAS[name].left_out)
    assert schema.get(KEYWORD, []) == [rule.entry() for rule in rules]
    assert (KEYWORD in schema) == bool(rules)
    for entry in schema.get(KEYWORD, []):
        assert set(entry) == {"rule", "version", "relates", "statement"}
        assert entry["rule"].startswith(EDP)
        term = entry["rule"].removeprefix(EDP)
        assert EDP_INDIVIDUALS[term] == f"{EDP}UnexpressedRule"
        assert entry["statement"] == EDP_DEFINITIONS[term]
        assert isinstance(entry["version"], int) and entry["version"] >= 1
        assert entry["relates"] and all(
            pointer.startswith("#/") and _resolves(schema, pointer)
            for pointer in entry["relates"]
        )


def test_a_pointer_that_resolves_to_nothing_is_found() -> None:
    schema = SCHEMAS["DataProductMetadata"].export()
    assert _resolves(schema, "#/properties/reference_period")
    assert not _resolves(schema, "#/properties/no_such_member")
    assert not _resolves(schema, "#/properties/reference_period/pattern")


def test_the_class_of_a_stated_rule_is_in_the_vocabulary() -> None:
    assert "UnexpressedRule" in EDP_CLASSES
    assert {rule.term for rule in STATED.values()} <= set(EDP_INDIVIDUALS)
