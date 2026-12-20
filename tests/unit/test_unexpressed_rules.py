"""A program finds what a published schema leaves unchecked, from published files alone.

ADR 0013, Confirmation, and #238 (CL-036). A reader of the platform's contracts has the
schemas under ``docs/schemas/``, the vocabulary their rules' IRIs resolve to
(``docs/vocab.ttl``, ADR 0006), and the keyword's name, which ``docs/SPEC.md`` documents.
So this test reads those and the corpus's documents, and imports nothing from the
platform; a test below fails if it does. It reads no rule's statement either, since a
program needs none of the words (decision 5).

What it shows for every stated rule: the rule is a term the vocabulary defines, its
version is a number, and its ``relates`` resolve in the schema and name the members at
which a document breaking it differs from a valid one. That the schema accepts such a
document, and the model refuses it, is ``tests/unit/test_schema_agreement.py``'s, which
reads the same corpus; that a schema without the keyword expresses every rule of its
model is ``tests/unit/test_schema_rules.py``'s.
"""

from __future__ import annotations

import ast
import copy
import json
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator
from rdflib import RDF, Graph, URIRef
from schema_locations import differences, locations, path, resolve

ROOT = Path(__file__).resolve().parents[2]
PUBLISHED = ROOT / "docs" / "schemas"
VOCABULARY = ROOT / "docs" / "vocab.ttl"
CORPUS = Path(__file__).parent / "schema_corpus"
#: As docs/SPEC.md names it for a reader.
KEYWORD = "x-edp-unexpressedRules"
#: The class of a stated rule, in the namespace of the rule's own IRI.
RULE_CLASS = "UnexpressedRule"

Schema = dict[str, Any]


def _published() -> dict[str, Schema]:
    return {
        file.relative_to(PUBLISHED).as_posix(): json.loads(file.read_text())
        for file in sorted(PUBLISHED.rglob("*.json"))
    }


def _latest() -> dict[str, tuple[str, Schema]]:
    """Each schema's latest version, by its family and file name."""
    latest: dict[str, tuple[tuple[int, ...], str, Schema]] = {}
    for name, schema in _published().items():
        family, version, file = name.split("/")
        key = f"{family}/{file.removesuffix('.json')}"
        number = tuple(int(part) for part in version.split("-"))
        if key not in latest or number > latest[key][0]:
            latest[key] = (number, name, schema)
    return {key: (name, schema) for key, (_, name, schema) in latest.items()}


def _stating() -> list[str]:
    return [name for name, schema in _published().items() if KEYWORD in schema]


EXAMPLES: dict[str, Any] = json.loads((CORPUS / "examples.json").read_text())
BREAKS: dict[str, dict[str, Any]] = json.loads((CORPUS / "stated_rules.json").read_text())


def entry_problems(schema: Schema) -> list[str]:
    """What a program could not read in the schema's statement of its rules."""
    problems = []
    for entry in schema.get(KEYWORD, []):
        rule = entry.get("rule")
        if set(entry) != {"rule", "version", "relates", "statement"}:
            problems.append(f"{rule}: members {sorted(entry)}")
        if not isinstance(entry.get("version"), int) or entry["version"] < 1:
            problems.append(f"{rule}: version {entry.get('version')!r}")
        if not entry.get("relates"):
            problems.append(f"{rule}: relates no member")
        for pointer in entry.get("relates", []):
            try:
                target = resolve(schema, pointer)
            except KeyError:
                problems.append(f"{rule}: {pointer} resolves to nothing")
                continue
            if not pointer.startswith("#/") or not isinstance(target, dict):
                problems.append(f"{rule}: {pointer} is not a subschema's location")
    return problems


def vocabulary_problems(schema: Schema, vocabulary: Graph) -> list[str]:
    """The stated rules that the vocabulary does not define as rules."""
    problems = []
    for entry in schema.get(KEYWORD, []):
        namespace = entry["rule"].rsplit("#", 1)[0] + "#"
        if (
            URIRef(entry["rule"]),
            RDF.type,
            URIRef(namespace + RULE_CLASS),
        ) not in vocabulary:
            problems.append(f"{entry['rule']} is not a {RULE_CLASS} in the vocabulary")
    return problems


def _broken(example: Any, changes: dict[str, Any]) -> Any:
    document = copy.deepcopy(example)
    for pointer, value in changes.items():
        *steps, last = path(document, pointer)
        parent = document
        for step in steps:
            parent = parent[step]
        parent[last] = value
    return document


def corpus_problems(schema: Schema, rule: str, changes: dict[str, Any]) -> list[str]:
    """Whether the corpus's document for a rule is valid against the schema and differs
    from the schema's valid example only at members that the rule's ``relates`` names."""
    stated = [entry for entry in schema.get(KEYWORD, []) if entry["rule"] == rule]
    if not stated:
        return [f"{rule} is not stated in {schema['title']}"]
    relates = set(stated[0]["relates"])
    example = EXAMPLES[schema["title"]]
    broken = _broken(example, changes)
    validator = Draft202012Validator(schema)
    problems = [
        f"{label} is not valid against the schema"
        for label, document in (("the example", example), ("the document", broken))
        if not validator.is_valid(document)
    ]
    changed = list(differences(example, broken))
    if not changed:
        problems.append(f"{rule}: the document is the example")
    problems += [
        f"{rule}: {list(where)} changed, which relates does not name"
        for where in changed
        if not locations(schema, where) & relates
    ]
    return problems


@pytest.fixture(scope="module")
def vocabulary() -> Graph:
    return Graph().parse(VOCABULARY, format="turtle")


def test_some_published_schema_states_a_rule() -> None:
    # Every test below would pass on a register with nothing in it.
    assert _stating()


@pytest.mark.parametrize("name", _stating())
def test_a_program_reads_each_stated_rule(name: str, vocabulary: Graph) -> None:
    schema = _published()[name]
    assert entry_problems(schema) == []
    assert vocabulary_problems(schema, vocabulary) == []


def _latest_rules() -> list[tuple[str, str]]:
    return [
        (name, entry["rule"])
        for name, schema in _latest().values()
        for entry in schema.get(KEYWORD, [])
    ]


def test_every_rule_the_latest_schemas_state_has_a_document_in_the_corpus() -> None:
    assert {rule for _, rule in _latest_rules()} == set(BREAKS)


@pytest.mark.parametrize(("name", "rule"), _latest_rules())
def test_a_document_breaking_a_rule_differs_only_where_the_rule_relates(
    name: str, rule: str
) -> None:
    schema = _published()[name]
    assert BREAKS[rule]["schema"] == schema["title"]
    assert corpus_problems(schema, rule, BREAKS[rule]["changes"]) == []


def _product() -> tuple[Schema, str, dict[str, Any]]:
    _, schema = _latest()["edp/DataProductMetadata"]
    rule = schema[KEYWORD][0]["rule"]
    return copy.deepcopy(schema), rule, BREAKS[rule]["changes"]


def test_a_statement_a_program_cannot_read_is_found(vocabulary: Graph) -> None:
    schema, rule, _ = _product()
    entry = schema[KEYWORD][0]
    entry["relates"] = [
        "#/properties/no_such_member",
        "#/properties/reference_period/pattern",
        "properties/reference_period",
    ]
    entry["version"] = "1"
    assert entry_problems(schema) == [
        f"{rule}: version '1'",
        f"{rule}: #/properties/no_such_member resolves to nothing",
        f"{rule}: #/properties/reference_period/pattern is not a subschema's location",
        f"{rule}: properties/reference_period resolves to nothing",
    ]
    entry["rule"] = rule.rsplit("#", 1)[0] + "#noSuchRule"
    assert vocabulary_problems(schema, vocabulary) == [
        f"{entry['rule']} is not a {RULE_CLASS} in the vocabulary"
    ]


def test_a_document_that_changes_another_member_is_found() -> None:
    schema, rule, changes = _product()
    elsewhere = {**changes, "/rule_id": "another_rule"}
    assert corpus_problems(schema, rule, elsewhere) == [
        f"{rule}: ['rule_id'] changed, which relates does not name"
    ]
    invalid = {"/reference_period": "2026-13"}
    assert corpus_problems(schema, rule, invalid) == [
        "the document is not valid against the schema"
    ]
    assert corpus_problems(schema, rule, {}) == [f"{rule}: the document is the example"]


def _imports(file: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(file.read_text())):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
    return found


def test_the_import_check_sees_both_forms(tmp_path: Path) -> None:
    module = tmp_path / "module.py"
    module.write_text("import datamesh.domain\nfrom datamesh.adapters import standards\n")
    assert _imports(module) == {"datamesh.domain", "datamesh.adapters"}


def test_this_reader_imports_nothing_from_the_platform() -> None:
    readers = (Path(__file__), ROOT / "scripts" / "schema_locations.py")
    imported = set().union(*(_imports(file) for file in readers))
    assert "schema_locations" in imported
    assert {name for name in imported if name.split(".")[0] == "datamesh"} == set()
