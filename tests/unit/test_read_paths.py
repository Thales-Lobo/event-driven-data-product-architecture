"""No read path bypasses the model (#156, D-035).

Every write is validated by the closed models, but that is not enough: #151 found that the
catalog served stored metadata without reading it through any model. Validation at write
time is insufficient if any read path bypasses the model. These checks make the remedy
structural, for the two kinds of read path the platform has:

- Python reads stored metadata only through ``read_record``, which checks the schema the
  record names before reading it openly (ADR 0005);
- the SQL consumption views read it by path, outside Python, so each path they read must
  be a member of the model stored in that table. A member renamed or removed in the model
  then fails here, instead of reading as ``NULL`` in a view that filters on it.
"""

from __future__ import annotations

import ast
import re
import types
from collections.abc import Iterator
from pathlib import Path
from typing import Annotated, Any, Union, get_args, get_origin

import pytest
from pydantic import BaseModel

from datamesh.domain.metadata import (
    BaseDataMetadata,
    CompositionLineageEntry,
    DataProductMetadata,
)
from datamesh.infrastructure import consumption_views

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "src" / "datamesh"

#: The model each table's ``asset_metadata`` column stores.
TABLES: dict[str, type[BaseModel]] = {
    "base_data": BaseDataMetadata,
    "data_product": DataProductMetadata,
}
#: A JSON path read in SQL: an optional table alias, the column, then its keys.
_PATH = re.compile(r"(?:\b(\w+)\.)?\basset_metadata((?:\s*->>?\s*'\w+')+)")
#: A path into one entry of ``composition_lineage``, unnested as ``edge``.
_EDGE = re.compile(r"\bedge((?:\s*->>?\s*'\w+')+)")
_KEY = re.compile(r"'(\w+)'")
_TABLE = re.compile(
    r"\b(?:FROM|JOIN)\s+(base_data|data_product)\b(?:\s+(?!ON\b|WHERE\b)(\w+))?"
)


def _reads_outside_read_record(tree: ast.Module) -> Iterator[int]:
    """The line of each ``x.asset_metadata`` read outside ``read_record``'s own body.

    A route that called ``read_open`` on a record's metadata would still discard unknown
    members, but would skip the check of the schema the record names, so only the one
    function that does both may read the column.
    """
    allowed: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "read_record":
            allowed.update(id(inner) for inner in ast.walk(node))
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Attribute)
            and node.attr == "asset_metadata"
            and isinstance(node.ctx, ast.Load)
            and id(node) not in allowed
        ):
            yield node.lineno


def test_python_reads_stored_metadata_only_through_the_open_reader() -> None:
    bypasses = [
        f"{path.relative_to(ROOT)}:{line}"
        for path in sorted(PACKAGE.rglob("*.py"))
        for line in _reads_outside_read_record(ast.parse(path.read_text()))
    ]
    assert bypasses == []


def test_the_python_check_sees_a_bypass() -> None:
    tree = ast.parse(
        "def read_record(model, record):\n"
        "    return read_open(model, record.asset_metadata)\n"
        "a = read_open(Model, record.asset_metadata)\n"
        "b = record.asset_metadata\n"
        "Row(asset_metadata=metadata.model_dump())\n"
    )
    assert sorted(_reads_outside_read_record(tree)) == [3, 4]


def _plain(annotation: Any) -> Any:
    """The type under ``Annotated`` and ``X | None``."""
    if get_origin(annotation) is Annotated:
        return _plain(get_args(annotation)[0])
    if get_origin(annotation) in (Union, types.UnionType):
        (inner,) = (arg for arg in get_args(annotation) if arg is not type(None))
        return _plain(inner)
    return annotation


def member(model: type[BaseModel], keys: list[str]) -> bool:
    """Whether ``keys`` is a path of members of ``model``."""
    head, *rest = keys
    if head not in model.model_fields:
        return False
    if not rest:
        return True
    inner = _plain(model.model_fields[head].annotation)
    return (
        isinstance(inner, type) and issubclass(inner, BaseModel) and member(inner, rest)
    )


def _sql_paths(sql: str) -> Iterator[tuple[type[BaseModel], list[str]]]:
    aliases = {alias or table: TABLES[table] for table, alias in _TABLE.findall(sql)}
    for alias, keys in _PATH.findall(sql):
        if not alias:
            (alias,) = aliases  # an unqualified column needs a single table
        yield aliases[alias], _KEY.findall(keys)
    for keys in _EDGE.findall(sql):
        yield CompositionLineageEntry, _KEY.findall(keys)


def test_every_path_a_consumption_view_reads_is_a_member_of_its_model() -> None:
    read = [
        (model, keys)
        for sql in consumption_views._STATEMENTS
        for model, keys in _sql_paths(sql)
    ]
    # Every mention of the column is a path the check parsed, so none escapes it.
    mentions = sum(sql.count("asset_metadata") for sql in consumption_views._STATEMENTS)
    assert sum(1 for model, _ in read if model is not CompositionLineageEntry) == mentions
    assert [
        f"{model.__name__}: {'.'.join(keys)}"
        for model, keys in read
        if not member(model, keys)
    ] == []


@pytest.mark.parametrize(
    ("model", "keys", "found"),
    [
        (BaseDataMetadata, ["governance", "sensitivity_level"], True),
        (BaseDataMetadata, ["governance", "sensitivity"], False),
        (DataProductMetadata, ["rule_id"], True),
        (DataProductMetadata, ["rule_id", "more"], False),
        (BaseDataMetadata, ["provenance", "raw_data_pointer"], True),
    ],
)
def test_a_path_is_a_member_only_if_every_key_is(
    model: type[BaseModel], keys: list[str], found: bool
) -> None:
    assert member(model, keys) is found
