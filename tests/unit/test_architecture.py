"""The layering and the plane rules, as checks on the import graph (#110).

ADR 0001's first two decisions carry the dissertation's structural argument: one
dependency direction around a domain that knows no standard and no infrastructure, and
three processes, one per plane. Review alone cannot keep them true, so these tests read
every import in ``src/datamesh`` and fail on one the architecture forbids: an
architecture fitness function.

The layers are the ones declared in ``pyproject.toml`` (``[tool.datamesh.coverage]``),
where every module belongs to exactly one (``test_coverage_by_layer.py``). The graph is
read with ``ast``: every ``import``, at module level, inside a function or under
``TYPE_CHECKING``. The package imports nothing dynamically, so the static graph is the
whole graph.
"""

from __future__ import annotations

import ast
import re
import sys
from collections.abc import Iterable, Iterator
from functools import cache
from pathlib import Path

import coverage_by_layer as cbl
import pytest

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / cbl.SOURCE_ROOT
LAYERS = cbl.load_layers(ROOT / "pyproject.toml")

#: The layers of the package each layer may import, as docs/ARCHITECTURE.md ("Layers")
#: states them. The process packages are composition roots: they wire any inner layer,
#: and never import one another, since each runs in its own container (ADR 0001,
#: decision 2).
INNER = frozenset(
    {
        "domain",
        "config",
        "adapters/sources",
        "adapters/standards",
        "infrastructure",
        "application",
    }
)
ALLOWED: dict[str, frozenset[str]] = {
    "domain": frozenset(),
    "config": frozenset(),
    "adapters/sources": frozenset({"domain"}),
    "adapters/standards": frozenset({"domain"}),
    "infrastructure": frozenset({"domain", "config"}),
    "application": INNER - {"application"},
    "api": INNER,
    "orchestrator": INNER,
    "catalog": INNER,
}


@cache
def _modules() -> dict[str, Path]:
    """Every module of the package, by dotted name (a package by its ``__init__``)."""
    modules = {}
    for path in sorted(PACKAGE.rglob("*.py")):
        parts = path.relative_to(PACKAGE.parent).with_suffix("").parts
        modules[".".join(parts[:-1] if parts[-1] == "__init__" else parts)] = path
    return modules


@cache
def _graph() -> dict[str, frozenset[str]]:
    """Each module of the package -> every dotted name it imports."""
    graph = {}
    for module, path in _modules().items():
        names: set[str] = set()
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                # The package imports absolutely; resolving a relative import is left out
                # rather than left untested.
                assert node.level == 0, f"{module}: a relative import, write it absolute"
                assert node.module is not None
                names.add(node.module)
                # "from package import module" loads that module too.
                names.update(f"{node.module}.{alias.name}" for alias in node.names)
        graph[module] = frozenset(names)
    return graph


def _layer(path: Path) -> str | None:
    """The layer a file of the package is in; None for a docstring-only ``__init__``."""
    file = cbl.SOURCE_ROOT + path.relative_to(PACKAGE).as_posix()
    claimed = [layer.name for layer in LAYERS if layer.contains(file)]
    return claimed[0] if claimed else None


def _layer_of(name: str) -> str | None:
    """The layer an imported name falls in, or None when it is not the package's."""
    parts = name.split(".")
    for end in range(len(parts), 1, -1):  # the longest prefix that is a module of ours
        path = _modules().get(".".join(parts[:end]))
        if path is not None:
            return _layer(path)
    return None


def _imports(modules: Iterable[str]) -> Iterator[tuple[str, str]]:
    for module in sorted(modules):
        for name in sorted(_graph()[module]):
            yield module, name


def _in_layer(layer: str) -> set[str]:
    return {m for m, path in _modules().items() if _layer(path) == layer}


def _reachable(process: str) -> set[str]:
    """Every module of the package that a process package loads, directly or not."""
    modules = _modules()
    seen: set[str] = set()
    stack = [m for m in modules if m == process or m.startswith(f"{process}.")]
    while stack:
        module = stack.pop()
        if module in seen:
            continue
        seen.add(module)
        for name in _graph()[module]:
            parts = name.split(".")
            # Importing a.b.c runs a/__init__ and a/b/__init__ as well.
            stack.extend(
                prefix
                for end in range(1, len(parts) + 1)
                if (prefix := ".".join(parts[:end])) in modules
            )
    return seen


def test_every_declared_layer_has_a_rule() -> None:
    assert set(ALLOWED) == {layer.name for layer in LAYERS}


@pytest.mark.parametrize("layer", sorted(ALLOWED))
def test_a_layer_imports_only_the_layers_it_may(layer: str) -> None:
    forbidden = [
        f"{module} imports {name} ({target})"
        for module, name in _imports(_in_layer(layer))
        if (target := _layer_of(name)) is not None
        and target != layer
        and target not in ALLOWED[layer]
    ]
    assert forbidden == []


def test_the_domain_imports_only_pydantic_and_the_standard_library() -> None:
    # What makes "no standard is part of the domain" checkable: it cannot import a
    # standard's library, a driver or a framework in the first place.
    allowed = {"datamesh", "pydantic", "__future__", *sys.stdlib_module_names}
    foreign = [
        f"{module} imports {name}"
        for module, name in _imports(_in_layer("domain"))
        if name.split(".")[0] not in allowed
    ]
    assert foreign == []


#: Words that belong to one country, one sector or the case study (D-051). A list finds
#: only what it names: that the period is always a month is a specificity with no word.
SPECIFIC = frozenset(
    {
        *("brazil", "brazilian", "brasil", "paulo", "europa", "eu", "lgpd", "gdpr"),
        *("government", "governmental", "agency", "ministry", "citizen"),
        *("seade", "ibge", "gdp", "pib"),
    }
)


def _specific_terms(source: str) -> set[str]:
    """The words of ``SPECIFIC`` in the code: in its names, in its strings, and in the
    docstrings of its classes, which the published schemas carry. A function's docstring
    and a comment may give an example."""
    tree = ast.parse(source)
    examples = {
        id(node.body[0].value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Module | ast.FunctionDef | ast.AsyncFunctionDef)
        and ast.get_docstring(node) is not None
        and isinstance(node.body[0], ast.Expr)
    }
    texts = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant):
            if isinstance(node.value, str) and id(node) not in examples:
                texts.append(node.value)
        else:
            names = (
                getattr(node, field, None) for field in ("id", "name", "attr", "arg")
            )
            texts += [name for name in names if isinstance(name, str)]
    words = re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])", " ".join(texts))
    return {word.lower() for word in words} & SPECIFIC


def test_the_domain_names_no_country_sector_or_case() -> None:
    # The architecture is general, and a public institution is where it is validated
    # (D-051). What is specific belongs to the boundary, where a deployment replaces it.
    found = {
        module: terms
        for module in _in_layer("domain")
        if (terms := _specific_terms(_modules()[module].read_text(encoding="utf-8")))
    }
    # The one known exception: the set of laws holds the code of a Brazilian law (#214).
    assert found == {"datamesh.domain.metadata": {"lgpd"}}


@pytest.mark.parametrize(
    "source",
    [
        'Law = Literal["gdpr"]',
        "class SeadeRecord: ...",
        "def f(gdp_value: float) -> None: ...",
        "record.ibge_table",
        'class Record:\n    """A reading from a ministry."""',
    ],
)
def test_a_specific_term_is_found_wherever_the_code_can_carry_it(source: str) -> None:
    assert len(_specific_terms(source)) == 1


def test_an_example_in_prose_is_not_a_specific_term() -> None:
    assert _specific_terms('def f() -> None:\n    """As GDP."""  # the LGPD') == set()


def test_the_catalog_reaches_no_kafka_code() -> None:
    # The publication plane keeps zero Kafka dependency, so discovery does not depend on
    # the broker being up (ADR 0001, decision 2).
    reached = _reachable("datamesh.catalog")
    kafka = [
        f"{module} imports {name}"
        for module, name in _imports(reached)
        if "kafka" in name.lower()
    ]
    assert kafka == []


def test_the_ingestion_plane_never_consumes_kafka() -> None:
    # A consumer in the api process would put the control plane inside request handling,
    # which ADR 0001 rejected.
    reached = _reachable("datamesh.api")
    consumers = [
        f"{module} imports {name}"
        for module, name in _imports(reached)
        if name in {"aiokafka.AIOKafkaConsumer", "datamesh.infrastructure.kafka_consumer"}
    ]
    assert consumers == []


def test_the_control_plane_serves_no_http_api() -> None:
    # Its one port is the metrics endpoint, which prometheus_client serves without a web
    # framework. Serving the platform's API from it would merge two planes.
    reached = _reachable("datamesh.orchestrator")
    frameworks = [
        f"{module} imports {name}"
        for module, name in _imports(reached)
        if name.split(".")[0] in {"fastapi", "starlette", "uvicorn"}
    ]
    assert frameworks == []


def test_every_domain_model_stays_closed() -> None:
    # ADR 0005: every write is closed, and open reading discards unknown members at the
    # boundary that deserializes. A domain model with extra="ignore" would make the write
    # path itself drop what it does not know.
    import importlib
    import inspect

    from pydantic import BaseModel

    models = {
        f"{name}.{cls.__name__}": cls.model_config.get("extra")
        for name in sorted(_in_layer("domain"))
        for _, cls in inspect.getmembers(importlib.import_module(name), inspect.isclass)
        if issubclass(cls, BaseModel) and cls.__module__ == name
    }
    assert models
    assert {model: extra for model, extra in models.items() if extra != "forbid"} == {}
