"""Where a JSON document differs from another, and where its schema validates each member.

A published schema states each rule it cannot express with the schema locations of the
members the rule relates (ADR 0013, decision 5). A reader of the schema maps an
instance location, such as the ``reference_period`` of a lineage entry, to those schema
locations, and so finds which rule a document's member is under. This module is that
reader's arithmetic: it reads JSON, and imports nothing from the platform, so a test
built on it shows what a program finds from the published files alone.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

Path = tuple[str | int, ...]


def differences(a: Any, b: Any, path: Path = ()) -> Iterator[Path]:
    """The instance locations at which two JSON documents differ."""
    if isinstance(a, dict) and isinstance(b, dict):
        for key in sorted(a.keys() | b.keys()):
            if key not in a or key not in b:
                yield (*path, key)
            else:
                yield from differences(a[key], b[key], (*path, key))
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for index, (x, y) in enumerate(zip(a, b, strict=True)):
            yield from differences(x, y, (*path, index))
    elif type(a) is not type(b) or a != b:
        # bool is a subclass of int and 1 == True, but JSON tells them apart.
        yield path


def resolve(document: Any, pointer: str) -> Any:
    """The value that a JSON Pointer (RFC 6901), as a URI fragment or not, names.

    KeyError if it names none."""
    node = document
    for token in _tokens(pointer):
        if isinstance(node, dict) and token in node:
            node = node[token]
        elif isinstance(node, list) and token.isdigit() and int(token) < len(node):
            node = node[int(token)]
        else:
            raise KeyError(pointer)
    return node


def path(document: Any, pointer: str) -> Path:
    """A JSON Pointer as an instance location in ``document``, array indices as ints."""
    found: list[str | int] = []
    node = document
    for token in _tokens(pointer):
        if isinstance(node, list):
            found.append(int(token))
            node = node[int(token)]
        else:
            found.append(token)
            node = node.get(token) if isinstance(node, dict) else None
    return tuple(found)


def _tokens(pointer: str) -> list[str]:
    body = pointer.removeprefix("#")
    if body and not body.startswith("/"):
        raise KeyError(pointer)
    return [t.replace("~1", "/").replace("~0", "~") for t in body.split("/")[1:]]


def locations(
    schema: dict[str, Any], path: Path, node: Any = None, at: str = "#"
) -> set[str]:
    """The schema locations an instance location may be validated at: each subschema
    reached by ``properties`` and ``items``, through a local ``$ref`` and each ``anyOf``
    branch. A location under a ``$ref`` is the referenced definition's, as a stated
    rule's ``relates`` names it."""
    node = schema if node is None else node
    if not isinstance(node, dict):
        return set()
    if isinstance(reference := node.get("$ref"), str) and reference.startswith("#/"):
        return locations(schema, path, resolve(schema, reference), reference)
    found: set[str] = set()
    for index, branch in enumerate(node.get("anyOf", [])):
        found |= locations(schema, path, branch, f"{at}/anyOf/{index}")
    if not path:
        return found | {at}
    head, rest = path[0], path[1:]
    if isinstance(head, str) and head in node.get("properties", {}):
        escaped = head.replace("~", "~0").replace("/", "~1")
        found |= locations(
            schema, rest, node["properties"][head], f"{at}/properties/{escaped}"
        )
    if isinstance(head, int) and isinstance(node.get("items"), dict):
        found |= locations(schema, rest, node["items"], f"{at}/items")
    return found
