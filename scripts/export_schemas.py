#!/usr/bin/env python3
"""Export the platform's JSON Schemas, or check them (#25, ADR 0005).

Without ``--check``, writes the file of each schema's declared version
(``datamesh.adapters.standards.json_schema.SCHEMAS``) from its model. It never rewrites a
published file, one that exists on the base revision: a changed model needs a new version.

With ``--check`` (the ``schemas`` CI job), fails when:

- a declared version's file is missing or is not exactly its model's export;
- a schema has a file for a version above the one the code declares;
- a file under ``docs/schemas/`` is not a valid JSON Schema 2020-12 document, or its
  ``$id`` is not its own URL;
- a file that exists on the base revision has changed or gone: a published version is
  immutable.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError

from datamesh.adapters.standards.json_schema import (
    DIALECT,
    DIRECTORY,
    REPOSITORY_URL,
    SCHEMAS,
)

#: Every published schema of the repository, the OpenLineage facets' included (#124).
ROOT = "docs/schemas"

#: Repository path -> content, for the files under ``ROOT``.
Files = Mapping[str, bytes]


def render(schema: Mapping[str, Any]) -> bytes:
    """A schema as it is committed: stable, readable, one trailing newline."""
    return (json.dumps(schema, indent=2, ensure_ascii=False) + "\n").encode()


def exports() -> dict[str, bytes]:
    """Each declared version's path and the file its model exports to."""
    return {schema.path: render(schema.export()) for schema in SCHEMAS.values()}


def _version(path: str) -> tuple[str, tuple[int, ...]] | None:
    """``(name, version)`` of a file under ``DIRECTORY``; None for anything else."""
    parts = path.removeprefix(f"{DIRECTORY}/").split("/")
    if not path.startswith(f"{DIRECTORY}/") or len(parts) != 2:
        return None
    segment, file = parts
    if not file.endswith(".json"):
        return None
    try:
        return file.removesuffix(".json"), tuple(int(n) for n in segment.split("-"))
    except ValueError:
        return None


def _document_problems(path: str, content: bytes) -> list[str]:
    try:
        schema = json.loads(content)
    except ValueError as error:
        return [f"{path}: not JSON ({error})"]
    problems = []
    if schema.get("$schema") != DIALECT:
        problems.append(f"{path}: $schema is not {DIALECT}")
    if schema.get("$id") != f"{REPOSITORY_URL}/{path}":
        problems.append(f"{path}: $id is not the file's own URL, {REPOSITORY_URL}/{path}")
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as error:
        problems.append(f"{path}: not a valid JSON Schema 2020-12 ({error.message})")
    return problems


def check(tree: Files, base: Files) -> list[str]:
    """Every way the committed schemas break the rules; empty when they hold."""
    problems: list[str] = []
    for path, expected in exports().items():
        if path not in tree:
            problems.append(f"{path}: missing; run scripts/export_schemas.py")
        elif tree[path] != expected:
            problems.append(
                f"{path}: is not its model's export. "
                + (
                    "It is published, so the change needs a new version (docs/SPEC.md)."
                    if path in base
                    else "Run scripts/export_schemas.py."
                )
            )
    declared = {
        name: tuple(int(n) for n in schema.version.split("."))
        for name, schema in SCHEMAS.items()
    }
    for path, content in sorted(tree.items()):
        problems.extend(_document_problems(path, content))
        found = _version(path)
        if found and found[0] in declared and found[1] > declared[found[0]]:
            problems.append(f"{path}: above the declared version of {found[0]}")
    for path, published in sorted(base.items()):
        if path not in tree:
            problems.append(f"{path}: published, and removed; a published version stays")
        elif tree[path] != published:
            problems.append(
                f"{path}: published, and changed; publish a new version instead"
            )
    return problems


def export(tree: Files, base: Files) -> tuple[dict[str, bytes], list[str]]:
    """The files to write, and the published ones the models no longer match."""
    writes: dict[str, bytes] = {}
    refused: list[str] = []
    for path, content in exports().items():
        if tree.get(path) == content:
            continue
        if path in base:
            refused.append(f"{path}: published; declare a new version (docs/SPEC.md)")
        else:
            writes[path] = content
    return writes, refused


def _tree(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted((root / ROOT).rglob("*.json"))
    }


def _git(*args: str) -> bytes:
    return subprocess.run(["git", *args], capture_output=True, check=True).stdout


def _base(ref: str) -> dict[str, bytes]:
    try:
        listed = _git("ls-tree", "-r", "--name-only", ref, "--", ROOT).decode().split()
    except subprocess.CalledProcessError as error:
        sys.exit(f"cannot read {ref}: {error.stderr.decode().strip()}")
    return {
        path: _git("show", f"{ref}:{path}") for path in listed if path.endswith(".json")
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="check, write nothing")
    parser.add_argument(
        "--base", default="origin/main", help="the revision whose schemas are published"
    )
    args = parser.parse_args(argv)
    root = Path(_git("rev-parse", "--show-toplevel").decode().strip())
    tree, base = _tree(root), _base(args.base)

    if args.check:
        problems = check(tree, base)
        for problem in problems:
            print(problem)
        if problems:
            return 1
        print(f"{len(tree)} schemas under {ROOT}/ are current, valid and unchanged")
        return 0

    writes, refused = export(tree, base)
    for path, content in writes.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_bytes(content)
        print(f"wrote {path}")
    for problem in refused:
        print(problem)
    return 1 if refused else 0


if __name__ == "__main__":
    sys.exit(main())
