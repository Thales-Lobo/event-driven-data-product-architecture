"""The per-layer coverage gate (#102): measurement, gates and the layer map."""

from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any

import coverage_by_layer as cbl
import pytest

ROOT = Path(__file__).resolve().parents[2]

LAYERS = [
    cbl.Layer("domain", "domain/", gate=90, unit=True),
    cbl.Layer("application", "application/", gate=50),
    cbl.Layer("config", "config.py", gate=0),
]


def _report(**files: tuple[int, int]) -> dict[str, Any]:
    """A ``coverage json`` report: file -> (covered, total), all as lines, no branches."""
    covered = sum(c for c, _ in files.values())
    total = sum(t for _, t in files.values())
    return {
        "files": {
            f"src/datamesh/{name.replace('__', '/')}.py": {
                "summary": {"covered_lines": c, "num_statements": t}
            }
            for name, (c, t) in files.items()
        },
        "totals": {"percent_covered": 100.0 * covered / total if total else 100.0},
    }


def _run(tmp_path: Path, full: dict[str, Any], unit: dict[str, Any]) -> int:
    (tmp_path / "all.json").write_text(json.dumps(full))
    (tmp_path / "unit.json").write_text(json.dumps(unit))
    layers = ",\n".join(
        f'{{ name = "{x.name}", path = "{x.path}", gate = {x.gate}, '
        f"unit = {str(x.unit).lower()} }}"
        for x in LAYERS
    )
    (tmp_path / "pyproject.toml").write_text(
        f"[tool.datamesh.coverage]\nlayers = [\n{layers}\n]\n"
    )
    return cbl.main(
        [
            "--all",
            str(tmp_path / "all.json"),
            "--unit",
            str(tmp_path / "unit.json"),
            "--pyproject",
            str(tmp_path / "pyproject.toml"),
        ]
    )


def test_lines_and_branches_count_together_as_in_coverage_py() -> None:
    report = {
        "files": {
            "src/datamesh/application/a.py": {
                "summary": {
                    "covered_lines": 8,
                    "num_statements": 10,
                    "covered_branches": 1,
                    "num_branches": 4,
                }
            }
        }
    }
    [result] = cbl.measure([LAYERS[1]], report, report)
    assert (result.covered, result.total) == (9, 14)


def test_a_layer_one_hundredth_below_its_gate_fails(tmp_path: Path) -> None:
    full = _report(domain__m=(10, 10), application__a=(4999, 10000), config=(1, 1))
    assert _run(tmp_path, full, full) == 1
    full = _report(domain__m=(10, 10), application__a=(5000, 10000), config=(1, 1))
    assert _run(tmp_path, full, full) == 0


def test_a_pure_layer_is_measured_from_the_unit_run_alone(tmp_path: Path) -> None:
    # Integration tests reach every domain line; the unit tests reach half of them.
    full = _report(domain__m=(10, 10), application__a=(10, 10), config=(1, 1))
    unit = _report(domain__m=(5, 10), application__a=(0, 10), config=(0, 1))
    assert _run(tmp_path, full, unit) == 1


def test_a_file_with_code_in_no_layer_fails(tmp_path: Path) -> None:
    full = _report(domain__m=(10, 10), config=(1, 1), application__a=(9, 10), x__y=(1, 1))
    assert cbl.unmapped(full, LAYERS) == ["src/datamesh/x/y.py"]
    assert _run(tmp_path, full, full) == 1
    # An empty module (an __init__.py) has nothing to cover and needs no layer.
    full = _report(domain__m=(10, 10), config=(1, 1), application__a=(9, 10), x__y=(0, 0))
    assert _run(tmp_path, full, full) == 0


def test_a_file_claimed_by_two_layers_fails() -> None:
    overlapping = [*LAYERS, cbl.Layer("domain models", "domain/models/", gate=0)]
    report = _report(domain__models__m=(1, 1))
    assert cbl.unmapped(report, overlapping) == ["src/datamesh/domain/models/m.py"]


@pytest.mark.parametrize(
    ("file", "claimed"),
    [
        ("src/datamesh/api/routes.py", True),
        (
            "src/datamesh/api_client/routes.py",
            False,
        ),  # a prefix of the name is not a match
        ("src/datamesh/config.py", False),
    ],
)
def test_a_package_layer_claims_its_own_files_only(file: str, claimed: bool) -> None:
    assert cbl.Layer("api", "api/", gate=0).contains(file) is claimed


def test_the_report_names_the_failing_layer_and_suggests_raising_a_gate(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    full = _report(domain__m=(8, 10), application__a=(7, 10), config=(1, 1))
    assert _run(tmp_path, full, full) == 1

    out = capsys.readouterr()
    assert "domain is at 80.00%, below its gate of 90%" in out.err
    assert (
        "| `application` | unit + integration | 70.00% | 50% | ok; raise the gate to 70 |"
        in (out.out)
    )
    assert summary.read_text() == out.out.removesuffix("\n")


def _has_code(path: Path) -> bool:
    body = ast.parse(path.read_text(encoding="utf-8")).body
    docstring_only = len(body) == 1 and isinstance(body[0], ast.Expr)
    return bool(body) and not docstring_only


def test_every_module_of_the_package_is_in_exactly_one_declared_layer() -> None:
    layers = cbl.load_layers(ROOT / "pyproject.toml")
    package = ROOT / cbl.SOURCE_ROOT
    stray = [
        str(path.relative_to(package))
        for path in sorted(package.rglob("*.py"))
        if _has_code(path)
        and sum(
            layer.contains(cbl.SOURCE_ROOT + path.relative_to(package).as_posix())
            for layer in layers
        )
        != 1
    ]
    assert stray == []
