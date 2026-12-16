#!/usr/bin/env python3
"""The ledger of measures, a row per measurement: ``docs/evaluation/metrics.csv`` (#202).

CI prints each measure in a job summary that expires, so the evaluation could not show how
they moved. This file keeps them. Three commands:

- ``append`` reads the files that the tools write (coverage.py's JSON, mutmut's results,
  pytest's JUnit XML) and adds their rows. No value is typed by hand.
- ``check`` fails when a row of the base branch was changed or removed, when a row is
  malformed or names a commit that is not on it, and when ``PLAN.md`` calls a milestone
  done that has no rows at its close.
- ``table`` renders one metric over time, as Markdown.

A wrong row stays, since the file only grows. A later row for the same point, metric and
scope corrects it, and the table shows the last one. Stdlib only, plus ``git``.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import astuple, dataclass, fields
from datetime import date
from pathlib import Path

import coverage_by_layer
import mutation_report
from check_record import _git, _show

LEDGER = "docs/evaluation/metrics.csv"
PLAN = "docs/PLAN.md"

#: Every metric the ledger holds, with its unit. A new one is declared here first.
UNITS = {
    "coverage": "percent",  # per architectural layer (scripts/coverage_by_layer.py)
    "tests": "count",  # per test layer
    "mutation_score": "percent",  # per module (scripts/mutation_report.py)
    "mutants_scored": "count",  # what the score is a share of
    "conformance_verified": "count",  # constraints with a negative control
    "conformance_vacuous": "count",  # constraints the document gives nothing to check
}
#: How a value was obtained: when the state existed, from its commit afterwards, or from
#: what the record said at the time.
BASES = ("measured", "remeasured", "recorded")
CLOSE = "close"
TOTAL = "total"
#: What a measurement depends on. Documents may differ from the commit measured.
MEASURED = ("src", "tests", "scripts", "pyproject.toml", "uv.lock")

#: What a milestone's close must hold. M0 had no tests, so there was nothing to measure.
#: M1 closed before mutation testing (#103) and the Data Cube (#27) existed.
EXEMPT = frozenset({"M0"})
REQUIRED = {"M1": frozenset({"coverage", "tests"})}

#: The property a test suite records for each conformance check, in its JUnit XML:
#: ``conformance_verified:RDF Data Cube`` (tests/unit/test_datacube.py).
CONFORMANCE = re.compile(r"^(conformance_verified|conformance_vacuous):(.+)$")
DONE = re.compile(r"^\| (M\d+) [^|]*\| \*\*done\*\*", re.MULTILINE)


@dataclass(frozen=True)
class Row:
    date: str  # of the commit, so that rows read in the order of the work
    milestone: str
    at: str  # "close", or the issue the measurement was taken for
    commit: str
    metric: str
    scope: str
    value: str
    unit: str
    basis: str
    source: str


COLUMNS = tuple(field.name for field in fields(Row))


def parse(text: str) -> list[Row]:
    reader = csv.reader(io.StringIO(text))
    if tuple(next(reader, ())) != COLUMNS:
        raise ValueError(f"the header is not {','.join(COLUMNS)}")
    rows = list(reader)
    for number, cells in enumerate(rows, start=2):
        if len(cells) != len(COLUMNS):
            raise ValueError(f"line {number} has {len(cells)} cells, not {len(COLUMNS)}")
    return [Row(*cells) for cells in rows]


def dump(rows: Iterable[Row], *, header: bool = False) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    if header:
        writer.writerow(COLUMNS)
    writer.writerows(astuple(row) for row in rows)
    return out.getvalue()


# --- Reading the tools' output: (metric, scope, value, source) ------------------------

Measure = tuple[str, str, float, str]


def coverage(pyproject: Path, full: Path, unit: Path) -> Iterator[Measure]:
    report = json.loads(full.read_text(encoding="utf-8"))
    results = coverage_by_layer.measure(
        coverage_by_layer.load_layers(pyproject),
        report,
        json.loads(unit.read_text(encoding="utf-8")),
    )
    for result in results:
        runs = "unit" if result.layer.unit else "unit + integration"
        source = f"scripts/coverage_by_layer.py ({runs})"
        yield "coverage", result.layer.name, result.percent, source
    total = float(report["totals"]["percent_covered"])
    yield "coverage", TOTAL, total, "coverage.py (unit + integration)"


def mutation(results: Path) -> Iterator[Measure]:
    tallies = mutation_report.parse(results.read_text(encoding="utf-8").splitlines())
    total = mutation_report.Tally()
    for tally in tallies.values():
        total.statuses.update(tally.statuses)
    for scope, tally in [*tallies.items(), (TOTAL, total)]:
        if tally.score is not None:
            module = scope.removeprefix("datamesh.")
            source = "mutmut, scripts/mutation_report.py"
            yield "mutation_score", module, tally.score, source
            yield "mutants_scored", module, tally.detected + tally.undetected, source


def suite(junit: Path) -> Iterator[Measure]:
    """The tests that ran, per test layer, and what each conformance check recorded."""
    root = ET.parse(junit).getroot()
    layers = Counter(
        case.attrib["classname"].split(".")[1]
        for case in root.iter("testcase")
        if case.find("skipped") is None
    )
    for layer, count in sorted(layers.items()):
        yield "tests", layer, count, "pytest --junitxml"
    for item in root.iter("property"):
        if match := CONFORMANCE.match(item.attrib["name"]):
            yield match[1], match[2], float(item.attrib["value"]), "pytest --junitxml"


# --- Checking --------------------------------------------------------------------------


def row_problems(row: Row) -> list[str]:
    problems = []
    if row.metric not in UNITS:
        problems.append(f"unknown metric {row.metric!r}")
    elif row.unit != UNITS[row.metric]:
        problems.append(f"{row.metric} is in {UNITS[row.metric]}, not {row.unit!r}")
    if row.basis not in BASES:
        problems.append(f"unknown basis {row.basis!r}")
    if not re.fullmatch(r"M\d+", row.milestone):
        problems.append(f"not a milestone: {row.milestone!r}")
    if row.at != CLOSE and not re.fullmatch(r"#\d+", row.at):
        problems.append(f"`at` is {CLOSE!r} or an issue, not {row.at!r}")
    if not re.fullmatch(r"[0-9a-f]{12}", row.commit):
        problems.append(f"not a 12-character commit: {row.commit!r}")
    if not re.fullmatch(r"\d+(\.\d+)?", row.value):
        problems.append(f"not a value: {row.value!r}")
    try:
        date.fromisoformat(row.date)
    except ValueError:
        problems.append(f"not a date: {row.date!r}")
    if not row.scope or not row.source:
        problems.append("a row names its scope and its source")
    return problems


def problems(text: str, base: str | None, plan: str, on_base: set[str]) -> list[str]:
    """What is wrong with the ledger, against the base branch's copy and the plan.

    ``on_base`` are the 12-character commits of the base branch. A measure of a commit
    that squash-merging discards could never be taken again.
    """
    found = []
    if base is not None and not text.startswith(base):
        found.append("a row of the base branch was changed or removed: only append")
    rows = parse(text)
    for number, row in enumerate(rows, start=2):
        found += [f"line {number}: {problem}" for problem in row_problems(row)]
        if row.commit not in on_base:
            found.append(
                f"line {number}: {row.commit} is not a commit of the base branch"
            )
    for row, count in Counter(rows).items():
        if count > 1:
            found.append(f"repeated row: {','.join(astuple(row))}")
    for milestone in DONE.findall(plan):
        if milestone in EXEMPT:
            continue
        held = {r.metric for r in rows if (r.milestone, r.at) == (milestone, CLOSE)}
        if missing := REQUIRED.get(milestone, frozenset(UNITS)) - held:
            found.append(
                f"{milestone} is done in {PLAN}, with no {', '.join(sorted(missing))}"
                f" at its close: run `{Path(__file__).name} append`"
            )
    return found


# --- Rendering -------------------------------------------------------------------------


def table(rows: Sequence[Row], metric: str) -> str:
    """One metric, a line per scope and a column per point, the total last."""
    chosen = [row for row in rows if row.metric == metric]
    points = list(dict.fromkeys((r.milestone, r.at, r.commit) for r in chosen))
    scopes = sorted(dict.fromkeys(r.scope for r in chosen), key=lambda s: s == TOTAL)
    cells = {((r.milestone, r.at, r.commit), r.scope): r.value for r in chosen}
    mark = "%" if UNITS[metric] == "percent" else ""
    lines = [
        f"| {metric} | "
        + " | ".join(f"{m} {at} (`{c[:7]}`)" for m, at, c in points)
        + " |",
        "|---|" + "---:|" * len(points),
    ]
    for scope in scopes:
        values = (cells.get((point, scope)) for point in points)
        shown = " | ".join("—" if v is None else f"{v}{mark}" for v in values)
        lines.append(f"| {scope} | {shown} |")
    return "\n".join(lines) + "\n"


def _number(value: float, unit: str) -> str:
    return f"{value:.2f}" if unit == "percent" else str(int(value))


def _append(root: Path, args: argparse.Namespace) -> int:
    if (args.coverage is None) != (args.coverage_unit is None):
        raise SystemExit("--coverage and --coverage-unit go together")
    measures: list[Measure] = []
    if args.coverage is not None:
        measures += coverage(root / "pyproject.toml", args.coverage, args.coverage_unit)
    if args.mutation is not None:
        measures += mutation(args.mutation)
    for junit in args.junit:
        measures += suite(junit)
    commit, day = _git(root, "show", "--no-patch", "--format=%H %cs", args.commit).split()
    changed = _git(root, "diff", "--name-only", commit, "--", *MEASURED).split()
    if args.basis == "measured" and changed:
        raise SystemExit(f"not {args.commit}: {', '.join(changed)} differ from it")
    rows = [
        Row(
            day,
            args.milestone,
            args.at,
            commit[:12],
            metric,
            scope,
            _number(value, UNITS[metric]),
            UNITS[metric],
            args.basis,
            source,
        )
        for metric, scope, value, source in measures
    ]
    ledger = root / LEDGER
    new = not ledger.exists()
    with ledger.open("a", encoding="utf-8", newline="") as handle:
        handle.write(dump(rows, header=new))
    print(f"appended {len(rows)} rows to {LEDGER}")
    return 0


def _check(root: Path, base_ref: str) -> int:
    base = _git(root, "merge-base", base_ref, "HEAD").strip()
    found = problems(
        (root / LEDGER).read_text(encoding="utf-8"),
        _show(root, base, LEDGER),
        (root / PLAN).read_text(encoding="utf-8"),
        {c[:12] for c in _git(root, "rev-list", base).split()},
    )
    for problem in found:
        print(f"{LEDGER}: {problem}", file=sys.stderr)
    if not found:
        print(f"{LEDGER} only grew (against {base_ref})")
    return 1 if found else 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    append = commands.add_parser("append", help="add the rows of one measurement")
    append.add_argument("--milestone", required=True, help="M2")
    append.add_argument("--at", default=CLOSE, help=f"{CLOSE!r} (default), or an issue")
    append.add_argument("--commit", required=True, help="the commit of main measured")
    append.add_argument("--basis", default="measured", choices=BASES)
    append.add_argument("--coverage", type=Path, help="unit + integration json")
    append.add_argument("--coverage-unit", type=Path, help="unit-only json")
    append.add_argument("--mutation", type=Path, help="mutmut results --all true")
    append.add_argument("--junit", type=Path, action="append", default=[])
    check = commands.add_parser("check", help="rows are only appended, and complete")
    check.add_argument("--base", default="origin/main")
    show = commands.add_parser("table", help="one metric over time, as Markdown")
    show.add_argument("metric", choices=sorted(UNITS))
    args = parser.parse_args(argv)

    root = Path(_git(Path.cwd(), "rev-parse", "--show-toplevel").strip())
    if args.command == "append":
        return _append(root, args)
    if args.command == "check":
        return _check(root, args.base)
    print(table(parse((root / LEDGER).read_text(encoding="utf-8")), args.metric), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
