#!/usr/bin/env python3
"""Gate coverage per architectural layer, not as one global number (#102).

A single total cannot see one layer regress while another improves: a drop in ``domain/``,
which carries the invariants, would hide behind integration tests raising
``infrastructure/``. So every layer has its own ratchet, declared in ``pyproject.toml``
under ``[tool.datamesh.coverage]``, and this script fails when any layer is below it.

Layers with no I/O (``unit = true``) are measured from the unit run alone: their claims
must be proven by tests that cannot pass by accident through a database. The others are
measured from the unit and integration run. Every measured file must belong to exactly one
layer, so the total cannot fall further than the layers do; the total is reported, not
gated.

Input is ``coverage json`` output (pytest-cov's ``--cov-report=json``). The percentage is
coverage.py's own: covered lines and branches over all lines and branches. Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

#: Where the layers' paths are rooted, as coverage.py reports file names.
SOURCE_ROOT = "src/datamesh/"


@dataclass(frozen=True)
class Layer:
    name: str
    path: str  # relative to SOURCE_ROOT: a package ("domain/") or a module ("config.py")
    gate: int
    unit: bool = False

    def contains(self, file: str) -> bool:
        relative = file.removeprefix(SOURCE_ROOT)
        return relative == self.path or relative.startswith(self.path.rstrip("/") + "/")


@dataclass(frozen=True)
class Result:
    layer: Layer
    covered: int
    total: int

    @property
    def percent(self) -> float:
        return 100.0 if self.total == 0 else 100.0 * self.covered / self.total

    @property
    def passed(self) -> bool:
        return self.percent >= self.layer.gate

    @property
    def raisable_to(self) -> int | None:
        """The ratchet's next value, once the layer measures a whole point above it."""
        floor = math.floor(self.percent)
        return floor if floor > self.layer.gate else None


def load_layers(pyproject: Path) -> list[Layer]:
    config = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    return [Layer(**entry) for entry in config["tool"]["datamesh"]["coverage"]["layers"]]


def _counts(summary: Mapping[str, Any]) -> tuple[int, int]:
    covered = int(summary["covered_lines"]) + int(summary.get("covered_branches", 0))
    total = int(summary["num_statements"]) + int(summary.get("num_branches", 0))
    return covered, total


def unmapped(report: Mapping[str, Any], layers: Sequence[Layer]) -> list[str]:
    """Measured files with code that no layer, or more than one, claims."""
    return sorted(
        file
        for file, data in report["files"].items()
        if _counts(data["summary"])[1] > 0
        and sum(layer.contains(file) for layer in layers) != 1
    )


def measure(
    layers: Sequence[Layer], full: Mapping[str, Any], unit: Mapping[str, Any]
) -> list[Result]:
    results = []
    for layer in layers:
        report = unit if layer.unit else full
        covered = total = 0
        for file, data in report["files"].items():
            if layer.contains(file):
                file_covered, file_total = _counts(data["summary"])
                covered += file_covered
                total += file_total
        results.append(Result(layer, covered, total))
    return results


def render(results: Sequence[Result], full: Mapping[str, Any]) -> str:
    lines = [
        "### Coverage per layer",
        "",
        "| Layer | Measured by | Coverage | Gate | |",
        "|---|---|---:|---:|---|",
    ]
    for result in results:
        if not result.passed:
            status = "**below the gate**"
        elif (raisable := result.raisable_to) is not None:
            status = f"ok; raise the gate to {raisable}"
        else:
            status = "ok"
        measured_by = "unit" if result.layer.unit else "unit + integration"
        lines.append(
            f"| `{result.layer.name}` | {measured_by} | {result.percent:.2f}%"
            f" | {result.layer.gate}% | {status} |"
        )
    total = float(full["totals"]["percent_covered"])
    lines += ["", f"Total, unit + integration: {total:.2f}% (reported, not gated)."]
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--all", required=True, type=Path, help="unit + integration json")
    parser.add_argument("--unit", required=True, type=Path, help="unit-only json")
    parser.add_argument("--pyproject", default=Path("pyproject.toml"), type=Path)
    args = parser.parse_args(argv)

    layers = load_layers(args.pyproject)
    full = json.loads(args.all.read_text(encoding="utf-8"))
    unit = json.loads(args.unit.read_text(encoding="utf-8"))
    results = measure(layers, full, unit)

    report = render(results, full)
    print(report)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write(report)

    failed = False
    for file in unmapped(full, layers):
        print(f"error: {file} is in no layer, or in several", file=sys.stderr)
        failed = True
    for result in results:
        if not result.passed:
            print(
                f"error: {result.layer.name} is at {result.percent:.2f}%, "
                f"below its gate of {result.layer.gate}%",
                file=sys.stderr,
            )
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
