"""Which version a schema change needs, by the table in docs/SPEC.md (#25, ADR 0005).

``classify`` compares two versions of one schema and returns the level the change needs:
MAJOR, MINOR or PATCH, or None when they are the same schema. Which changes a reader
absorbs depends on its kind, so the reader is an argument:

- a **closed** reader changes first (the ingestion plane), so a widening is MINOR;
- **open** readers change after their writer (events, stored records), so a widening is
  MAJOR, and removing an optional member is MINOR: they discard what old documents carry.

The comparison covers what Pydantic emits: objects with ``properties`` and ``required``,
``$defs`` compared by name, nullable unions, ``anyOf``, ``enum``, ``type``, ``items``, and
numeric and length bounds. Any other difference is one it cannot classify, which counts as
MAJOR, so the check can be too strict, never too lenient.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from enum import IntEnum
from typing import Any, Literal

Reader = Literal["closed", "open"]


class Level(IntEnum):
    PATCH = 1
    MINOR = 2
    MAJOR = 3


@dataclass(frozen=True)
class Change:
    level: Level
    where: str
    what: str


#: Keywords that annotate and never change which documents are valid. ``default`` is not
#: one of them here: a reader fills a missing member with it, so changing it changes what
#: an old document means.
_ANNOTATIONS = frozenset({"title", "description", "examples", "$comment"})
#: Bounds where a larger value accepts more documents, and where it accepts fewer.
_UPPER = frozenset({"maximum", "exclusiveMaximum", "maxLength", "maxItems"})
_LOWER = frozenset({"minimum", "exclusiveMinimum", "minLength", "minItems"})
#: Keywords handled below, beside the annotations and the bounds.
_STRUCTURAL = frozenset(
    {
        "properties",
        "required",
        "$defs",
        "anyOf",
        "enum",
        "type",
        "items",
        "$schema",
        "$id",
    }
)


def _widen(reader: Reader) -> Level:
    """A widening breaks an open reader that has not been upgraded, never a closed one."""
    return Level.MINOR if reader == "closed" else Level.MAJOR


def _types(schema: Mapping[str, Any]) -> frozenset[str]:
    declared = schema["type"]
    types = {declared} if isinstance(declared, str) else set(declared)
    if "number" in types:
        types.add("integer")  # every integer is a number
    return frozenset(types)


def _compare_set(
    old: frozenset[Any], new: frozenset[Any], where: str, what: str, reader: Reader
) -> Iterator[Change]:
    if old == new:
        return
    if old < new:
        yield Change(_widen(reader), where, f"{what} widened")
    elif new < old:
        yield Change(Level.MAJOR, where, f"{what} narrowed")
    else:
        yield Change(Level.MAJOR, where, f"{what} changed")


def _compare_bound(
    key: str, old: Mapping[str, Any], new: Mapping[str, Any], where: str, reader: Reader
) -> Iterator[Change]:
    before, after = old.get(key), new.get(key)
    if before == after:
        return
    looser = (
        after is None
        or (before is not None and key in _UPPER and after > before)
        or (before is not None and key in _LOWER and after < before)
    )
    if looser:
        yield Change(_widen(reader), where, f"{key} loosened")
    else:
        yield Change(Level.MAJOR, where, f"{key} tightened")


def _compare_members(
    old: Mapping[str, Any], new: Mapping[str, Any], where: str, reader: Reader
) -> Iterator[Change]:
    before, after = old.get("properties", {}), new.get("properties", {})
    was_required, is_required = set(old.get("required", [])), set(new.get("required", []))
    if before.keys() - after.keys() and after.keys() - before.keys():
        # A diff cannot tell a rename from two unrelated edits, and a rename silently
        # loses the value for a reader that knows the old name: read it as one.
        yield Change(Level.MAJOR, where, "members removed and added together: a rename")
    for name in sorted(before.keys() - after.keys()):
        if reader == "closed" or name in was_required:
            yield Change(Level.MAJOR, f"{where}/{name}", "member removed")
        else:
            yield Change(Level.MINOR, f"{where}/{name}", "optional member removed")
    for name in sorted(after.keys() - before.keys()):
        level = Level.MAJOR if name in is_required else Level.MINOR
        yield Change(level, f"{where}/{name}", "member added")
    for name in sorted(before.keys() & after.keys()):
        old_member, new_member = before[name], after[name]
        if name in is_required - was_required:
            yield Change(Level.MAJOR, f"{where}/{name}", "member made required")
        elif name in was_required - is_required:
            yield Change(_widen(reader), f"{where}/{name}", "member made optional")
            # Every old document carries a member that was required, so the default it
            # gains as an optional one never applies to them.
            old_member, new_member = (
                _without(old_member, "default"),
                _without(new_member, "default"),
            )
        yield from _compare(old_member, new_member, f"{where}/{name}", reader)


def _compare_alternatives(
    old: Sequence[Any], new: Sequence[Any], where: str, reader: Reader
) -> Iterator[Change]:
    if len(old) == len(new):
        for index, (before, after) in enumerate(zip(old, new, strict=True)):
            yield from _compare(before, after, f"{where}/anyOf/{index}", reader)
    elif all(option in new for option in old):
        yield Change(_widen(reader), where, "alternative added")
    elif all(option in old for option in new):
        yield Change(Level.MAJOR, where, "alternative removed")
    else:
        yield Change(Level.MAJOR, where, "alternatives changed")


def _without(schema: Any, key: str) -> Any:
    if not isinstance(schema, dict):
        return schema
    return {k: v for k, v in schema.items() if k != key}


_NULL = {"type": "null"}


def _nullable(schema: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """A schema without its ``null`` alternative (Pydantic's ``X | None``), and whether it
    had one."""
    options = schema.get("anyOf")
    if not (isinstance(options, list) and len(options) == 2 and _NULL in options):
        return schema, False
    [other] = [option for option in options if option != _NULL]
    return {**_without(schema, "anyOf"), **other}, True


def _compare(old: Any, new: Any, where: str, reader: Reader) -> Iterator[Change]:
    if old == new:
        return
    if not (isinstance(old, dict) and isinstance(new, dict)):
        yield Change(Level.MAJOR, where, "changed")
        return
    (old, was_nullable), (new, is_nullable) = _nullable(old), _nullable(new)
    if is_nullable and not was_nullable:
        yield Change(_widen(reader), where, "null accepted")
    elif was_nullable and not is_nullable:
        yield Change(Level.MAJOR, where, "null refused")
    for key in sorted((old.keys() | new.keys()) - _STRUCTURAL):
        if old.get(key) == new.get(key):
            continue
        if key in _ANNOTATIONS:
            yield Change(Level.PATCH, where, f"{key} changed")
        elif key in _UPPER | _LOWER:
            yield from _compare_bound(key, old, new, where, reader)
        else:
            yield Change(Level.MAJOR, where, f"{key} changed, which cannot be classified")
    if (
        "properties" in old
        or "properties" in new
        or "required" in old
        or "required" in new
    ):
        yield from _compare_members(old, new, where, reader)
    for name in sorted(old.get("$defs", {}).keys() & new.get("$defs", {}).keys()):
        yield from _compare(
            old["$defs"][name], new["$defs"][name], f"#/$defs/{name}", reader
        )
    if "type" in old and "type" in new:
        yield from _compare_set(_types(old), _types(new), where, "type", reader)
    elif old.get("type") != new.get("type"):
        yield Change(Level.MAJOR, where, "type added or removed")
    if "enum" in old and "enum" in new:
        yield from _compare_set(
            frozenset(old["enum"]), frozenset(new["enum"]), where, "enum", reader
        )
    elif old.get("enum") != new.get("enum"):
        level = _widen(reader) if "enum" in old else Level.MAJOR
        yield Change(level, where, "enum removed" if "enum" in old else "enum added")
    if old.get("anyOf") != new.get("anyOf"):
        if "anyOf" in old and "anyOf" in new:
            yield from _compare_alternatives(old["anyOf"], new["anyOf"], where, reader)
        else:
            yield Change(
                Level.MAJOR, where, "anyOf added or removed, which cannot be classified"
            )
    if old.get("items") != new.get("items"):
        yield from _compare(old.get("items"), new.get("items"), f"{where}/items", reader)


def changes(
    old: Mapping[str, Any], new: Mapping[str, Any], reader: Reader
) -> list[Change]:
    """Every difference between two versions of one schema, with the level it needs."""
    return list(_compare(old, new, "#", reader))


def classify(
    old: Mapping[str, Any], new: Mapping[str, Any], reader: Reader
) -> Level | None:
    """The level the change from ``old`` to ``new`` needs; None for one same schema."""
    return max((change.level for change in changes(old, new, reader)), default=None)


def members(schema: Mapping[str, Any]) -> frozenset[str]:
    """Every member a schema declares, as ``<object>/<name>``, its ``$defs`` included."""
    found = {f"#/{name}" for name in schema.get("properties", {})}
    for definition, body in schema.get("$defs", {}).items():
        found |= {f"#/$defs/{definition}/{name}" for name in body.get("properties", {})}
    return frozenset(found)


def bump(old: tuple[int, ...], new: tuple[int, ...]) -> Level | None:
    """The level a version number moved by; None if it did not move forward."""
    if new <= old:
        return None
    if new[0] > old[0]:
        return Level.MAJOR
    return Level.MINOR if new[1] > old[1] else Level.PATCH
