#!/usr/bin/env python3
"""Fail when the record changes other than forward (ADR 0008).

The record is the evidence the dissertation is written from, so it changes only by
addition. This compares the working tree with the merge base of ``--base``, the branch a
PR merges into:

- **Accepted ADRs** (decision 3). Once an ADR's status is no longer ``proposed``, only two
  places may change: its status block (the ``- Status:`` item and its continuation lines),
  and a final ``## Amendments`` section, which only grows, one dated item per amendment
  naming its PR. Anything else is a new ADR that supersedes it.
- **The divergence log** (decision 5). Rows never change or move, and IDs run in sequence.
  A new row cites the qualification, has a rationale of its own (not empty, not a
  placeholder, not a copy of another row's), names where the dissertation changes, and
  marks a supersession as ``**Supersedes D-0NN**`` or ``**Supersedes part of D-0NN**``,
  which the generated view of the log reads.
- **The thesis map** (decision 7). Every ADR, divergence row and finding is placed in
  ``docs/THESIS_MAP.md``, which names nothing that does not exist. Findings are numbered
  in sequence.

A heuristic cannot tell whether a rationale is right: it rejects the empty and the
boilerplate, and review does the rest. Stdlib only, plus ``git``.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ADR_DIR = "docs/adr"
LOG_PATH = "docs/DIVERGENCE_LOG.md"
MAP_PATH = "docs/THESIS_MAP.md"
FINDINGS_PATH = "docs/FINDINGS.md"
FINDING = re.compile(r"^## (F-\d{3}):", re.MULTILINE)
PLACED = re.compile(r"\b(?:D|F)-\d{3}\b|\bADR \d{4}\b")
ADR_FILE = re.compile(r"^\d{4}-[a-z0-9-]+\.md$")
AMENDMENTS = "## Amendments"
AMENDMENT_ITEM = re.compile(r"^- \d{4}-\d{2}-\d{2} \(#\d+\): \S")

COLUMNS = 7  # ID, date, milestone/PR, qualification, implemented, rationale, impact
KINDS = re.compile(r"^\*\*(Extends|Refines|Contradicts|Concretizes|Gap)\b")
# Where in the qualification (or, for the impact, the dissertation) a row is about.
LOCATION = re.compile(
    r"§\s?\d|\bpp?\. ?\d|\bFig\. ?\d|\bListing ?\d|\bTable ?\d|\bEq\. ?\d|\bCh\. ?\d"
)
SUPERSEDES = re.compile(r"\*\*Supersedes (?:part of )?(D-\d{3})\*\*")
# The generated view quotes the part, so a partial supersession names it after a colon.
UNNAMED_PART = re.compile(r"\*\*Supersedes part of D-\d{3}\*\*(?!:\s*[^\s.])")
INFORMAL_SUPERSEDES = re.compile(r"(?i)supersed\w*\W+(?:[\w'\u2019]+\W+){0,4}?D-\d{3}")
# A rationale's own words: what is left once pointers and placeholders are removed.
CITATIONS = re.compile(
    r"`[^`]*`|\[[^\]]*\]\([^)]*\)|#\d+|D-\d{3}|ADR \d{4}|§\s?[\d.]+"
    r"|pp?\. ?\d+(?:[\u2013-]\d+)?"
)
PLACEHOLDERS = re.compile(
    r"(?i)\b(?:tbd|todo|n/a|as above|see above|same as|see (?:the )?(?:pr|adr|issue)|"
    r"prototype scope|out of scope|for simplicity|tracked in|lorem ipsum)\b"
)
WORD = re.compile(r"[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ'\u2019-]+")
MIN_RATIONALE_WORDS = 20


@dataclass(frozen=True)
class Problem:
    path: str
    line: int
    message: str


# --- ADRs -----------------------------------------------------------------------------


def adr_status(text: str) -> str:
    """The first word of the status, lower-cased: proposed, accepted, superseded, ..."""
    match = re.search(r"^- Status: (\w+)", text, re.MULTILINE)
    return match.group(1).lower() if match else ""


def _without_status(lines: list[str]) -> list[str]:
    """The lines, with the status block folded into one fixed line so it may change."""
    out: list[str] = []
    in_block = False
    for line in lines:
        if line.startswith("- Status:"):
            out.append("- Status: …")
            in_block = True
        elif in_block and line.startswith("  "):
            continue
        else:
            in_block = False
            out.append(line)
    return out


def _split_amendments(lines: list[str]) -> tuple[list[str], list[str]]:
    if AMENDMENTS not in lines:
        return lines, []
    at = lines.index(AMENDMENTS)
    return lines[:at], lines[at:]


def _trim(lines: list[str]) -> list[str]:
    end = len(lines)
    while end and not lines[end - 1].strip():
        end -= 1
    return lines[:end]


def _first_difference(old: list[str], new: list[str]) -> int:
    for index, (a, b) in enumerate(zip(old, new, strict=False)):
        if a != b:
            return index
    return min(len(old), len(new))


def _line_of(text_lines: list[str], wanted: str, default: int) -> int:
    return text_lines.index(wanted) + 1 if wanted in text_lines else default


def adr_problems(path: str, base: str | None, new: str | None) -> list[Problem]:
    """What changed in one ADR file that decision 3 does not allow."""
    if base is None or adr_status(base) == "proposed":
        return []  # a new ADR, or a draft: nothing accepted yet
    if new is None:
        return [
            Problem(path, 1, "an accepted ADR is never deleted or renamed: supersede it")
        ]
    new_lines = new.splitlines()
    base_body, base_amend = _split_amendments(_without_status(base.splitlines()))
    new_body, new_amend = _split_amendments(_without_status(new_lines))
    problems: list[Problem] = []
    if _trim(base_body) != _trim(new_body):
        index = _first_difference(_trim(base_body), _trim(new_body))
        changed = _trim(new_body)[index] if index < len(_trim(new_body)) else ""
        problems.append(
            Problem(
                path,
                _line_of(new_lines, changed, 1),
                "an accepted ADR's body changed: append to a final `## Amendments` "
                "section, or supersede it with a new ADR (ADR 0008, decision 3)",
            )
        )
    if base_amend and _trim(new_amend)[: len(_trim(base_amend))] != _trim(base_amend):
        problems.append(
            Problem(
                path,
                _line_of(new_lines, AMENDMENTS, 1),
                "an earlier amendment changed: amendments are only appended",
            )
        )
    added = _trim(new_amend)[len(_trim(base_amend)) :] if base_amend else _trim(new_amend)
    for line in added:
        if line.startswith("## ") and line != AMENDMENTS:
            problems.append(
                Problem(
                    path,
                    _line_of(new_lines, line, 1),
                    "`## Amendments` is the last section",
                )
            )
        elif line.startswith("- ") and not AMENDMENT_ITEM.match(line):
            problems.append(
                Problem(
                    path,
                    _line_of(new_lines, line, 1),
                    "an amendment starts `- YYYY-MM-DD (#PR): `",
                )
            )
    return problems


# --- The divergence log ---------------------------------------------------------------


@dataclass(frozen=True)
class Row:
    line: int
    raw: str
    cells: tuple[str, ...]

    @property
    def id(self) -> str:
        return self.cells[0]


def parse_rows(text: str) -> list[Row]:
    return [
        Row(
            number,
            line,
            tuple(cell.strip() for cell in line.strip().strip("|").split(" | ")),
        )
        for number, line in enumerate(text.splitlines(), start=1)
        if line.startswith("| D-")
    ]


def own_words(rationale: str) -> list[str]:
    """The rationale's words once citations, code and placeholders are removed."""
    return WORD.findall(PLACEHOLDERS.sub(" ", CITATIONS.sub(" ", rationale)))


def _normalized(text: str) -> str:
    return " ".join(word.lower() for word in WORD.findall(text))


def row_problems(row: Row, earlier: list[Row]) -> list[Problem]:
    """What a new row lacks (ADR 0008, decision 5)."""

    def problem(message: str) -> Problem:
        return Problem(LOG_PATH, row.line, f"{row.id}: {message}")

    if len(row.cells) != COLUMNS:
        return [problem(f"has {len(row.cells)} columns, not {COLUMNS}")]
    _, date, milestone, qualification, implemented, rationale, impact = row.cells
    problems: list[Problem] = []
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        problems.append(problem("the date is YYYY-MM-DD"))
    if not (re.search(r"\bM\d\b", milestone) and re.search(r"#\d+", milestone)):
        problems.append(
            problem("Milestone/PR names the milestone (M0 to M6) and a PR or issue")
        )
    if not LOCATION.search(qualification):
        problems.append(
            problem(
                '"What the qualification states" cites where: a section (§), page (p.), '
                "figure, listing, table or equation"
            )
        )
    if not KINDS.match(implemented):
        problems.append(
            problem(
                '"What was implemented" starts with its kind in bold: Extends, Refines, '
                "Contradicts, Concretizes or Gap"
            )
        )
    ids = {other.id for other in earlier}
    for target in SUPERSEDES.findall(implemented):
        if target not in ids:
            problems.append(problem(f"supersedes {target}, which is not an earlier row"))
    if UNNAMED_PART.search(implemented):
        problems.append(
            problem(
                "name the part after the marker: **Supersedes part of D-0NN**: the part"
            )
        )
    if INFORMAL_SUPERSEDES.search(SUPERSEDES.sub(" ", implemented)):
        problems.append(
            problem(
                "mark a supersession as **Supersedes D-0NN** or **Supersedes part of "
                "D-0NN**, so the log in force can read it"
            )
        )
    words = own_words(rationale)
    if len(words) < MIN_RATIONALE_WORDS:
        problems.append(
            problem(
                f"the rationale has {len(words)} words of its own once citations and "
                f"placeholders are removed; it needs {MIN_RATIONALE_WORDS}: say why"
            )
        )
    copies = [
        other.id
        for other in earlier
        if len(other.cells) == COLUMNS
        and _normalized(other.cells[5]) == _normalized(rationale)
    ]
    if copies:
        problems.append(problem(f"the rationale copies {copies[0]}'s"))
    if not LOCATION.search(impact):
        problems.append(
            problem(
                '"Impact on the dissertation text" names where: a section (§), chapter '
                "(Ch.), figure, listing, table or equation"
            )
        )
    return problems


def log_problems(base: str | None, new: str) -> list[Problem]:
    base_rows = parse_rows(base) if base is not None else []
    new_rows = parse_rows(new)
    problems: list[Problem] = []
    for index, old in enumerate(base_rows):
        if index >= len(new_rows):
            problems.append(
                Problem(LOG_PATH, 1, f"{old.id} was removed: the log is append-only")
            )
        elif new_rows[index].raw != old.raw:
            problems.append(
                Problem(
                    LOG_PATH,
                    new_rows[index].line,
                    f"{old.id} changed or moved: the log is append-only; add a row that "
                    "supersedes it",
                )
            )
    for index, row in enumerate(new_rows):
        expected = f"D-{index + 1:03d}"
        if row.id != expected:
            problems.append(
                Problem(
                    LOG_PATH,
                    row.line,
                    f"{row.id} is out of sequence: expected {expected}",
                )
            )
    for index in range(len(base_rows), len(new_rows)):
        problems.extend(row_problems(new_rows[index], new_rows[:index]))
    return problems


# --- The thesis map -------------------------------------------------------------------


def map_problems(map_text: str, expected: set[str], findings: list[str]) -> list[Problem]:
    """Every record is placed in the map, the map names no record that does not exist, and
    findings run in sequence (ADR 0008, decisions 6 and 7)."""
    problems = [
        Problem(FINDINGS_PATH, 1, f"{found} is out of sequence: expected F-{index:03d}")
        for index, found in enumerate(findings, start=1)
        if found != f"F-{index:03d}"
    ]
    placed = set(PLACED.findall(map_text))
    for missing in sorted(expected - placed):
        problems.append(
            Problem(MAP_PATH, 1, f"{missing} is not placed in the thesis map (ADR 0008)")
        )
    for dangling in sorted(placed - expected):
        problems.append(Problem(MAP_PATH, 1, f"names {dangling}, which does not exist"))
    return problems


def records(log: str, findings: str, adr_names: set[str]) -> tuple[set[str], list[str]]:
    """The identifiers the map must place, and the findings in the order they appear."""
    finding_ids = FINDING.findall(findings)
    adrs = {f"ADR {name[:4]}" for name in adr_names}
    return {row.id for row in parse_rows(log)} | set(finding_ids) | adrs, finding_ids


# --- git ------------------------------------------------------------------------------


def _git(root: Path, *args: str) -> str:
    command = ["git", "-C", str(root), *args]
    return subprocess.run(command, capture_output=True, check=True, text=True).stdout


def _show(root: Path, commit: str, path: str) -> str | None:
    try:
        return _git(root, "show", f"{commit}:{path}")
    except subprocess.CalledProcessError:
        return None


def _read(root: Path, path: str) -> str | None:
    file = root / path
    return file.read_text(encoding="utf-8") if file.exists() else None


def evaluate(root: Path, base_ref: str) -> list[Problem]:
    commit = _git(root, "merge-base", base_ref, "HEAD").strip()
    base_adrs = {
        Path(name).name
        for name in _git(root, "ls-tree", "--name-only", commit, f"{ADR_DIR}/").split()
        if ADR_FILE.match(Path(name).name)
    }
    new_adrs = {p.name for p in (root / ADR_DIR).glob("*.md") if ADR_FILE.match(p.name)}
    problems: list[Problem] = []
    for name in sorted(base_adrs | new_adrs):
        path = f"{ADR_DIR}/{name}"
        problems += adr_problems(path, _show(root, commit, path), _read(root, path))
    log = _read(root, LOG_PATH)
    if log is None:
        return [*problems, Problem(LOG_PATH, 1, "the divergence log is missing")]
    problems += log_problems(_show(root, commit, LOG_PATH), log)
    thesis_map, findings = _read(root, MAP_PATH), _read(root, FINDINGS_PATH)
    if thesis_map is None or findings is None:
        missing = MAP_PATH if thesis_map is None else FINDINGS_PATH
        return [
            *problems,
            Problem(missing, 1, "is missing (ADR 0008, decisions 6 and 7)"),
        ]
    expected, finding_ids = records(log, findings, new_adrs)
    return problems + map_problems(thesis_map, expected, finding_ids)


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
    print(f"the record changes only forward (against {args.base})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
