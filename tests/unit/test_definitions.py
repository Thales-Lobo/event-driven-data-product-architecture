"""Product definitions are insert-only: ADR 0007's precondition (decision 6).

A product version's completeness and its PROV plan's input ports read the product's
definition, which is one unversioned row. Both stay fixed for an immutable version only
while nothing changes a definition once it is written. #31 loads definitions from YAML,
which makes them changeable, so it must version them first. Until then, these fail on a
second writer.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterator
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "datamesh"
DEFINITION = "DataProductDefinition"
#: The definition's columns, which an assignment to a loaded row would change.
COLUMNS = frozenset(
    {"product_id", "rule_id", "rule_version", "dependencies", "business_metadata"}
    | {"governance_metadata", "laws_not_inherited"}
)


def _name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def _modules() -> Iterator[tuple[str, ast.Module]]:
    for path in sorted(SRC.rglob("*.py")):
        yield path.relative_to(SRC).as_posix(), ast.parse(path.read_text(), str(path))


def _uses_definitions(tree: ast.Module) -> bool:
    return any(_name(node) == DEFINITION for node in ast.walk(tree))


def test_only_the_seed_creates_a_definition() -> None:
    creators = {
        module
        for module, tree in _modules()
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and _name(node.func) == DEFINITION
    }
    assert creators == {"api/seed.py"}


def test_no_code_changes_a_definition_once_written() -> None:
    # Three ways to change a row: assign to a loaded row's column, merge an instance over
    # it, or issue an UPDATE, through the ORM or as SQL.
    offenders = []
    for module, tree in _modules():
        reads_definitions = module != "infrastructure/models.py" and _uses_definitions(
            tree
        )
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Constant)
                and isinstance(node.value, str)
                and re.search(r"(?i)\bupdate\s+data_product_definition\b", node.value)
            ):
                offenders.append((module, "UPDATE in SQL"))
            if not reads_definitions:
                continue
            if isinstance(node, ast.Assign | ast.AugAssign | ast.AnnAssign):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                offenders += [
                    (module, f"assigns .{target.attr}")
                    for target in targets
                    if isinstance(target, ast.Attribute) and target.attr in COLUMNS
                ]
            if isinstance(node, ast.Call) and (
                _name(node.func) == "merge"
                or (
                    _name(node.func) == "update"
                    and any(_name(arg) == DEFINITION for arg in node.args)
                )
            ):
                offenders.append((module, f"calls {_name(node.func)}()"))
    assert offenders == []


def test_the_seed_inserts_a_definition_only_when_none_exists() -> None:
    tree = ast.parse((SRC / "api" / "seed.py").read_text())
    guarded = {
        id(call)
        for branch in ast.walk(tree)
        if isinstance(branch, ast.If)
        and isinstance(branch.test, ast.Compare)
        and isinstance(branch.test.ops[0], ast.Is)
        and _name(branch.test.left) == "existing"
        for call in ast.walk(branch)
        if isinstance(call, ast.Call)
    }
    adds = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and _name(node.func) == "add"
    ]
    assert adds
    assert all(id(add) in guarded for add in adds)
