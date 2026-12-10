"""What a schema change needs, row by row of docs/SPEC.md's table (#25, ADR 0005).

The schemas are built from Pydantic models, as the platform's are, so the classifier is
tested on exactly the shapes it meets in practice.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

import export_schemas as es
import pytest
import schema_versions as sv
from pydantic import BaseModel, ConfigDict, Field

from datamesh.adapters.standards.json_schema import REPOSITORY_URL, SCHEMAS, schema_path

MAJOR, MINOR, PATCH = sv.Level.MAJOR, sv.Level.MINOR, sv.Level.PATCH


class _Closed(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Base(_Closed):
    key: str
    note: str | None = None
    kind: Literal["a", "b"] = "a"
    count: int = Field(ge=0, le=10)


class AddOptional(Base):
    extra: int | None = None


class AddRequired(Base):
    extra: int


class NoteRequired(_Closed):
    key: str
    note: str
    kind: Literal["a", "b"] = "a"
    count: int = Field(ge=0, le=10)


class RemoveOptional(_Closed):
    key: str
    kind: Literal["a", "b"] = "a"
    count: int = Field(ge=0, le=10)


class RemoveRequired(_Closed):
    note: str | None = None
    kind: Literal["a", "b"] = "a"
    count: int = Field(ge=0, le=10)


class KeyOptional(_Closed):
    key: str | None = None
    note: str | None = None
    kind: Literal["a", "b"] = "a"
    count: int = Field(ge=0, le=10)


class KeyNullable(_Closed):
    key: str | None  # still required, and now null is a value
    note: str | None = None
    kind: Literal["a", "b"] = "a"
    count: int = Field(ge=0, le=10)


class MoreKinds(_Closed):
    key: str
    note: str | None = None
    kind: Literal["a", "b", "c"] = "a"
    count: int = Field(ge=0, le=10)


class FewerKinds(_Closed):
    key: str
    note: str | None = None
    kind: Literal["a"] = "a"
    count: int = Field(ge=0, le=10)


class HigherBound(_Closed):
    key: str
    note: str | None = None
    kind: Literal["a", "b"] = "a"
    count: int = Field(ge=0, le=20)


class LowerBound(_Closed):
    key: str
    note: str | None = None
    kind: Literal["a", "b"] = "a"
    count: int = Field(ge=0, le=5)


class Renamed(_Closed):
    key: str
    remark: str | None = None
    kind: Literal["a", "b"] = "a"
    count: int = Field(ge=0, le=10)


class Annotated(_Closed):
    """A described model."""

    key: str = Field(description="What the key is.")
    note: str | None = None
    kind: Literal["a", "b"] = "a"
    count: int = Field(ge=0, le=10)


class OtherDefault(_Closed):
    key: str
    note: str | None = None
    kind: Literal["a", "b"] = "b"
    count: int = Field(ge=0, le=10)


def _schema(model: type[BaseModel]) -> dict[str, Any]:
    schema = model.model_json_schema()
    schema.pop("title")  # the class name, which differs between versions only here
    return schema


#: One case per row of docs/SPEC.md's table: (new model, closed reader, open readers).
ROWS: dict[str, tuple[type[BaseModel], sv.Level, sv.Level]] = {
    "add an optional member": (AddOptional, MINOR, MINOR),
    "add a required member": (AddRequired, MAJOR, MAJOR),
    "make an optional member required": (NoteRequired, MAJOR, MAJOR),
    "remove an optional member": (RemoveOptional, MAJOR, MINOR),
    "remove a required member": (RemoveRequired, MAJOR, MAJOR),
    "widen: make a member optional": (KeyOptional, MINOR, MAJOR),
    "widen: accept null": (KeyNullable, MINOR, MAJOR),
    "widen: add an enum value": (MoreKinds, MINOR, MAJOR),
    "widen: loosen a bound": (HigherBound, MINOR, MAJOR),
    "narrow: remove an enum value": (FewerKinds, MAJOR, MAJOR),
    "narrow: tighten a bound": (LowerBound, MAJOR, MAJOR),
    "rename a member": (Renamed, MAJOR, MAJOR),
    "change annotations only": (Annotated, PATCH, PATCH),
    "change a default, which cannot be classified": (OtherDefault, MAJOR, MAJOR),
}


@pytest.mark.parametrize("row", sorted(ROWS))
@pytest.mark.parametrize("reader", ["closed", "open"])
def test_each_change_needs_the_level_spec_gives_it_for_its_reader(
    row: str, reader: Literal["closed", "open"]
) -> None:
    model, closed, open_ = ROWS[row]
    expected = closed if reader == "closed" else open_
    assert sv.classify(_schema(Base), _schema(model), reader) == expected


@pytest.mark.parametrize("reader", ["closed", "open"])
def test_the_same_schema_needs_no_version(reader: Literal["closed", "open"]) -> None:
    assert sv.classify(_schema(Base), _schema(Base), reader) is None


def test_a_member_of_a_nested_definition_is_classified_where_it_is() -> None:
    class Inner(_Closed):
        x: int

    class Outer(_Closed):
        inner: Inner

    class Inner2(_Closed):
        x: int
        y: int | None = None

    class Outer2(_Closed):
        inner: Inner2

    old, new = Outer.model_json_schema(), Outer2.model_json_schema()
    # Same definition name in both, as a new version of a platform model would have.
    new["$defs"] = {"Inner": new["$defs"].pop("Inner2")}
    new["properties"]["inner"]["$ref"] = "#/$defs/Inner"
    new["title"] = old["title"]
    assert sv.changes(old, new, "open") == [
        sv.Change(PATCH, "#/$defs/Inner", "title changed"),
        sv.Change(MINOR, "#/$defs/Inner/y", "member added"),
    ]


def test_version_numbers_move_by_the_level_of_their_largest_part() -> None:
    assert sv.bump((1, 0, 0), (2, 0, 0)) == MAJOR
    assert sv.bump((1, 0, 0), (1, 1, 0)) == MINOR
    assert sv.bump((1, 1, 0), (1, 1, 1)) == PATCH
    assert sv.bump((1, 1, 0), (1, 0, 9)) is None


EVENT = SCHEMAS["BaseDataUpdated"]
TREE = es._tree(Path(__file__).resolve().parents[2])
#: Versions after BaseDataUpdated's current one, so the scenarios hold whatever it is.
_MAJOR, _MINOR, _PATCH = map(int, EVENT.version.split("."))
NEXT_PATCH = f"{_MAJOR}.{_MINOR}.{_PATCH + 1}"


def _next_minor(step: int = 1) -> str:
    return f"{_MAJOR}.{_MINOR + step}.0"


def _version(version: str, edit: Any = None) -> tuple[str, bytes]:
    """The current BaseDataUpdated schema, edited, published as ``version``."""
    schema = json.loads(TREE[EVENT.path])
    path = schema_path(EVENT.name, version)
    schema["$id"] = f"{REPOSITORY_URL}/{path}"
    if edit:
        edit(schema)
    return path, es.render(schema)


def _add(name: str) -> Any:
    return lambda schema: schema["properties"].update({name: {"type": "string"}})


def test_the_check_rejects_a_version_numbered_below_its_change() -> None:
    path, content = _version(NEXT_PATCH, _add("note"))
    assert es.version_problems({**TREE, path: content}) == [
        f"{path}: from {EVENT.version}, a open reader needs a MINOR version"
        " (#/note: member added)"
    ]
    path, content = _version(_next_minor(), _add("note"))
    assert es.version_problems({**TREE, path: content}) == []


def test_the_check_rejects_a_retired_member_brought_back() -> None:
    added = _version(_next_minor(1), _add("note"))
    # An optional member removed: MINOR for open readers.
    removed = _version(_next_minor(2))
    back = _version(_next_minor(3), _add("note"))
    tree = {**TREE, **dict([added, removed, back])}
    assert es.version_problems(tree) == [f"{back[0]}: reuses retired members ['#/note']"]


@pytest.mark.parametrize("name", sorted(SCHEMAS))
def test_every_published_schema_is_unchanged_by_its_own_comparison(name: str) -> None:
    schema = json.loads(TREE[SCHEMAS[name].path])
    assert sv.classify(schema, schema, SCHEMAS[name].reader) is None
