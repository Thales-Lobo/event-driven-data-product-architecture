#!/usr/bin/env python3
"""The register of claims (``docs/evaluation/CLAIMS.md``) keeps its history (#212).

Two claims turned out to say too much after they were written down, and nothing recorded
that they had changed. This compares the register with the merge base of ``--base``, the
branch a PR merges into, and fails when:

- a row is incomplete, out of sequence, or has an unknown kind, status or date;
- something a row cites does not exist: a file, a test, a row, a finding, an ADR;
- a row's evidence is not of the kind its status names;
- a row disappeared, or its claim or status changed with no new line under ``## Changes``;
- a line under ``## Changes`` was edited, or the last one for a row is not its status.

It cannot tell whether the evidence supports the claim. That is the cold-start audit's
work (#216). Stdlib only, plus ``git``.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from check_record import (
    ADR_DIR,
    ADR_FILE,
    FINDINGS_PATH,
    LOG_PATH,
    PLACED,
    Problem,
    _git,
    _read,
    _show,
    records,
)

REGISTER = "docs/evaluation/CLAIMS.md"

KINDS = frozenset({"contribution", "novelty", "limitation", "conformance"})
#: What the evidence of each status must cite. The others say why in their own words.
STATUSES: dict[str, re.Pattern[str] | None] = {
    "proposed": None,
    "verified against the literature": re.compile(r"\]\(https?://"),
    "verified by test": re.compile(r"`tests/[^`]+`"),
    "verified by record": re.compile(r"\b[DF]-\d{3}\b"),
    "narrowed": None,
    "refuted": None,
    #: The divergence row whose decision withdrew it: a claim is never dropped silently.
    "withdrawn": re.compile(r"\bD-\d{3}\b"),
}
CLAIM_CELLS = 7  # ID, kind, claim, asserted in, evidence, refuted by, status
CHANGE_CELLS = 5  # date, row, from, to, why
STATUS = re.compile(r"^(.+) \((\d{4}-\d{2}-\d{2})\)$")
#: A path of this repository in backticks, with the test it names, if any.
PATH = re.compile(r"`((?:docs|src|tests|scripts)/[^`:]*)(?:::(\w+))?`")


@dataclass(frozen=True)
class Line:
    number: int
    cells: tuple[str, ...]


@dataclass(frozen=True)
class Claim:
    line: int
    id: str
    kind: str
    claim: str
    asserted_in: str
    evidence: str
    refuted_by: str
    status: str
    since: str  # the date of the status


def _table(text: str, heading: str, row: re.Pattern[str]) -> list[Line]:
    """The rows of the section's table, without its header and its rule."""
    lines: list[Line] = []
    inside = False
    for number, line in enumerate(text.splitlines(), start=1):
        if line.startswith("## "):
            inside = line == heading
        elif inside and row.match(line):
            cells = line.strip().removeprefix("|").removesuffix("|").split("|")
            lines.append(Line(number, tuple(cell.strip() for cell in cells)))
    return lines


def claim_lines(text: str) -> list[Line]:
    return _table(text, "## Claims", re.compile(r"^\| CL-"))


def change_lines(text: str) -> list[Line]:
    return _table(text, "## Changes", re.compile(r"^\| (?!Date \|)"))


def _is_date(text: str) -> bool:
    try:
        return date.fromisoformat(text).isoformat() == text
    except ValueError:
        return False


def _claim(line: Line) -> Claim | None:
    if len(line.cells) != CLAIM_CELLS or not (found := STATUS.match(line.cells[6])):
        return None
    name, kind, claim, asserted_in, evidence, refuted_by, _ = line.cells
    return Claim(
        line.number,
        name,
        kind,
        claim,
        asserted_in,
        evidence,
        refuted_by,
        status=found[1],
        since=found[2],
    )


def parse(text: str) -> list[Claim]:
    """The rows that can be read. ``form_problems`` reports the others."""
    return [claim for line in claim_lines(text) if (claim := _claim(line))]


def form_problems(text: str) -> list[Problem]:
    problems: list[Problem] = []
    for index, line in enumerate(claim_lines(text), start=1):
        name = line.cells[0]

        def report(message: str, name: str = name, number: int = line.number) -> None:
            problems.append(Problem(REGISTER, number, f"{name}: {message}"))

        if name != f"CL-{index:03d}":
            report(f"is out of sequence: expected CL-{index:03d}")
        if len(line.cells) != CLAIM_CELLS:
            report(f"has {len(line.cells)} cells, not {CLAIM_CELLS}")
            continue
        if any(cell in {"", "—", "-"} for cell in line.cells):
            report("has an empty cell: say what is missing")
        claim = _claim(line)
        if claim is None:
            report("the status is `<status> (YYYY-MM-DD)`")
            continue
        if claim.kind not in KINDS:
            report(f"unknown kind {claim.kind!r}")
        if not _is_date(claim.since):
            report(f"not a date: {claim.since!r}")
        if claim.status not in STATUSES:
            report(f"unknown status {claim.status!r}")
        elif (needed := STATUSES[claim.status]) and not needed.search(claim.evidence):
            report(f"is {claim.status}, and its evidence cites nothing of that kind")
    return problems


def citation_problems(root: Path, text: str, known: set[str]) -> list[Problem]:
    """What the register's tables cite that does not exist."""
    problems = []
    for line in [*claim_lines(text), *change_lines(text)]:
        cells = " | ".join(line.cells)
        missing = sorted(set(PLACED.findall(cells)) - known)
        for path, test in PATH.findall(cells):
            content = root / path
            if not content.exists():
                missing.append(path)
            elif test and not re.search(
                rf"^(?:async )?def {test}\(", content.read_text("utf-8"), re.MULTILINE
            ):
                missing.append(f"{path}::{test}")
        problems += [
            Problem(REGISTER, line.number, f"cites {name}, which does not exist")
            for name in missing
        ]
    return problems


def history_problems(text: str, base: str | None) -> list[Problem]:
    """What changed without its line, in this version and against the base branch's."""
    problems: list[Problem] = []
    claims = {claim.id: claim for claim in parse(text)}
    changes = change_lines(text)
    last: dict[str, tuple[str, str]] = {}  # row -> its last change's (status, date)
    latest = ""
    for line in changes:

        def report(message: str, number: int = line.number) -> None:
            problems.append(Problem(REGISTER, number, message))

        if len(line.cells) != CHANGE_CELLS or "" in line.cells:
            report(f"a change has {CHANGE_CELLS} cells, none of them empty")
            continue
        day, row, before, after, _ = line.cells
        if not _is_date(day) or day < latest:
            report(f"{day!r} is not a date, or is earlier than the line above")
        latest = max(latest, day)
        if row not in claims:
            report(f"{row} is not a row of the register")
        for status in (before, after):
            if status not in STATUSES:
                report(f"unknown status {status!r}")
        if row in last and last[row][0] != before:
            report(f"{row} was {last[row][0]!r} before this line, not {before!r}")
        last[row] = (after, day)
    for row, (status, day) in last.items():
        claim = claims.get(row)
        if claim and (claim.status, claim.since) != (status, day):
            problems.append(
                Problem(
                    REGISTER,
                    claim.line,
                    f"{row} is {claim.status} ({claim.since}), and its last change says "
                    f"{status} ({day})",
                )
            )
    if base is None:
        return problems

    old_changes = [line.cells for line in change_lines(base)]
    if [line.cells for line in changes][: len(old_changes)] != old_changes:
        problems.append(Problem(REGISTER, 1, "a line of Changes was edited: only append"))
    recorded = {line.cells[1] for line in changes[len(old_changes) :] if line.cells[1:]}
    for old in parse(base):
        new = claims.get(old.id)
        if new is None:
            problems.append(
                Problem(REGISTER, 1, f"{old.id} was removed: a claim's row stays")
            )
        elif old.id not in recorded and (old.claim, old.status) != (
            new.claim,
            new.status,
        ):
            problems.append(
                Problem(
                    REGISTER,
                    new.line,
                    f"{old.id}'s claim or status changed with no line in Changes",
                )
            )
    return problems


def evaluate(root: Path, base_ref: str) -> list[Problem]:
    text = _read(root, REGISTER)
    if text is None:
        return [Problem(REGISTER, 1, "the register of claims is missing")]
    adrs = {p.name for p in (root / ADR_DIR).glob("*.md") if ADR_FILE.match(p.name)}
    known, _ = records(
        _read(root, LOG_PATH) or "", _read(root, FINDINGS_PATH) or "", adrs
    )
    base = _show(root, _git(root, "merge-base", base_ref, "HEAD").strip(), REGISTER)
    return [
        *form_problems(text),
        *citation_problems(root, text, known),
        *history_problems(text, base),
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--base", default="origin/main", help="the branch the change merges into"
    )
    args = parser.parse_args(argv)
    root = Path(_git(Path.cwd(), "rev-parse", "--show-toplevel").strip())
    problems = evaluate(root, args.base)
    in_actions = os.environ.get("GITHUB_ACTIONS") == "true"
    for problem in problems:
        print(f"{problem.path}:{problem.line}: {problem.message}")
        if in_actions:
            print(f"::error file={problem.path},line={problem.line}::{problem.message}")
    if problems:
        return 1
    print(f"{REGISTER} is complete, and keeps its history (against {args.base})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
