#!/usr/bin/env python3
"""Mutation score per module, from ``mutmut results --all true`` (#103).

The mutation score is the share of mutants the tests detect: detected / (mutants -
excluded). It measures whether the tests would notice a small wrong change, which coverage
cannot: a line can be executed by a test that checks nothing about it.

- **Detected:** killed (a test failed), timeout (the mutant hung) or segfault.
- **Undetected:** survived (every test passed), no tests (no test reaches the function)
  and suspicious (slower than expected but passing). These count against the score.
- **Excluded:** caught by type check, the mutants ``mypy --strict`` rejects. CI runs mypy
  on every PR, so such a change can never be merged: it is stillborn, and leaving it out
  is the standard treatment (Papadakis et al., 2019). Also excluded: skipped.

Writes a Markdown table to stdout and, in GitHub Actions, to the job summary. Stdlib only.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

DETECTED = frozenset({"killed", "timeout", "segfault"})
UNDETECTED = frozenset({"survived", "no tests", "suspicious"})
EXCLUDED = frozenset({"caught by type check", "skipped"})

# A mutant is <module>.x_<function>__mutmut_<n>, or <module>.xǁ<Class>ǁ<method>...
_NAME = re.compile(r"^(?P<module>[\w.]+?)\.xǁ|^(?P<module_>[\w.]+?)\.x_")


@dataclass
class Tally:
    statuses: Counter[str] = field(default_factory=Counter)

    @property
    def detected(self) -> int:
        return sum(self.statuses[s] for s in DETECTED)

    @property
    def undetected(self) -> int:
        return sum(self.statuses[s] for s in UNDETECTED)

    @property
    def score(self) -> float | None:
        scored = self.detected + self.undetected
        return None if scored == 0 else 100.0 * self.detected / scored


def parse(lines: Iterable[str]) -> dict[str, Tally]:
    """Tally each module's mutants by status. An unknown status fails, not guessed."""
    tallies: dict[str, Tally] = {}
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        name, _, status = line.rpartition(": ")
        if status not in DETECTED | UNDETECTED | EXCLUDED:
            raise ValueError(f"unknown mutant status {status!r} in {line!r}")
        match = _NAME.match(name)
        if match is None:
            raise ValueError(f"not a mutmut mutant name: {name!r}")
        module = match["module"] or match["module_"]
        tallies.setdefault(module, Tally()).statuses[status] += 1
    return dict(sorted(tallies.items()))


def _row(label: str, tally: Tally) -> str:
    s = tally.statuses
    score = "—" if tally.score is None else f"{tally.score:.1f}%"
    return (
        f"| {label} | {sum(s.values())} | {tally.detected} | {s['survived']} "
        f"| {s['no tests']} | {s['caught by type check']} | {score} |"
    )


def render(tallies: dict[str, Tally]) -> str:
    total = Tally()
    for tally in tallies.values():
        total.statuses.update(tally.statuses)
    lines = [
        "### Mutation score per module",
        "",
        "| Module | Mutants | Detected | Survived | No tests"
        " | Stillborn (mypy) | Score |",
        "|---|---:|---:|---:|---:|---:|---:|",
        *(_row(f"`{module}`", tally) for module, tally in tallies.items()),
        _row("**Total**", total),
    ]
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("results", type=Path, help="output of mutmut results --all true")
    args = parser.parse_args(argv)

    report = render(parse(args.results.read_text(encoding="utf-8").splitlines()))
    print(report)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
