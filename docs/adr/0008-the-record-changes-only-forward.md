# ADR 0008: The record changes only forward

- Date: 2026-12-11
- Status: accepted. Decisions 1 to 3 are the maintainer's (2026-12-11, in #104 and #166). Decisions
  4 to 8 are the agent's recommendation under the maintainer's steer of the same day, and may be
  rejected in review.
- Supersedes two parts of [ADR 0002](0002-repository-automation.md). Decision 4's Dependabot title,
  `fix(deps):`, becomes `deps:`. Decision 9's changelog row gets a new reader, and its "ADRs
  0001–0003 gain the section when they are next amended" now means an appended amendment. ADR
  0002's other decisions stand.
- Implementation:
  - #166: decisions 1 and 2, and this record;
  - #167: decisions 3 to 5 and their check;
  - #168: decisions 6 and 7;
  - #169: decision 8.

## Context and problem statement

This repository's claim is auditability and traceability (TR, §2.7). Its own record is the evidence
the dissertation will be written from: PR bodies, commit history, ADRs and the divergence log. The
dissertation will be written once the implementation is essentially complete, so until then the
documents carry the reasoning (maintainer, 2026-12-11). Four pressures met in one week.

1. **Rewriting merged PRs for the notes.** 0.1.0's release notes mark #92 and #93 as breaking.
   N3 in #104 asked whether to edit those merged PR bodies so the notes read better.
2. **What the notes hide.** release-please hides `refactor`, `build`, `chore` and `style` by
   default; #154 showed `test` and `ci` (N1). Among what is still hidden is #144, which stopped the
   repository's own polling. That is one of the most thematically significant changes in the
   project.
3. **ADR immutability is a hope.** "Never edit an accepted ADR" is a rule in `CLAUDE.md` and
   `CONTRIBUTING.md` (#163) that nothing checks. ADRs 0002 and 0004 had already been edited in place
   after they were accepted. A blanket block would meet a legitimate typo or dead link and then be
   bypassed, which is worse than no rule (maintainer).
4. **The record does not carry the reasoning to the dissertation.**
   - A divergence row's rationale is asked for, not checked: eleven rows, ten of them from the M0
     baseline, give fewer than twenty words of it.
   - Nothing organizes the record by research question.
   - Empirical results are filed as divergence rows or as an ADR's precondition. Examples are the
     read-path bypass (D-035) and the product definition that is not versioned (ADR 0007,
     decision 6).
   - Superseded chains must be reconstructed to learn what holds now (D-010, D-018, D-021, D-022).

## Decision drivers

- **The record is evidence.** It changes only forward: what was believed stays readable, and a
  correction shows as a correction.
- **A rule nothing checks is a description** (ADR 0002, decision 9). Each rule here has a check, or
  says why it cannot.
- **A rule needs a legitimate path for legitimate edits**, or it gets bypassed.
- **The dissertation is written by walking its sections**, not by digging through history.
- **No new tooling.** The checks use the Python standard library and `git`, like
  `check_plan_sync.py`.

## Considered options

### Release notes

1. **release-please's defaults.** Rejected: they hide #144, the build from the lock (#76) and the
   gates of #71.
2. **Every type shown.** Rejected: style commits and automated updates are noise. Dependabot's own
   PRs record an update better, with its advisory and the upstream release notes.
3. **The engineering record** (chosen, decision 2).

### How to hide automated updates

1. **Dependabot titled `chore(deps):`, with `chore` hidden.** Rejected: on this history every
   `chore` changed something the record needs (decision 2), and hiding the type would hide them.
2. **Keep `fix(deps):` and filter by author.** Rejected: release-please has no author filter.
3. **A `deps` type reserved for Dependabot** (chosen). Conventional Commits 1.0.0 allows types other
   than `feat` and `fix`, and release-please already knows `deps`.

### ADR immutability

1. **Convention only** (the status quo). Rejected: ADRs 0002 and 0004 show it was not followed.
2. **A blanket block.** Rejected: the first legitimate typo bypasses it (maintainer).
3. **A block with two open places**, the status block and a final `## Amendments` section (chosen,
   the maintainer's escape hatch). An edit then becomes part of the record instead of hiding in it.

### Where findings go

1. **Divergence rows** (the status quo). Rejected: a row records a departure from the qualification.
   A finding may depart from nothing the qualification says, and it generalizes beyond one row.
2. **ADRs.** Rejected: an ADR records a choice among options, and a finding is not chosen.
3. **A document of their own, with their own template** (chosen).

### What holds now

1. **Mark superseded rows in place.** Rejected: the log is append-only.
2. **A hand-written summary.** Rejected: it drifts from the log.
3. **A view generated from the log and checked in CI** (chosen).

## Decision

1. **Merged history is never revised for presentation.** None of these is edited so that something
   derived from it reads better (release notes, a changelog, a summary):
   - a merged PR's title or body;
   - a commit message;
   - an accepted ADR's body;
   - a divergence row.

   A factual error is corrected forward: by a comment on the merged PR, an ADR amendment, or a new
   divergence row. release-please's commit override, written into a merged PR's body, is not used.
   - **N3 (#104) is declined on this ground.** 0.1.0's notes keep "⚠ BREAKING CHANGES" for #92 and
     #93. Semantic Versioning (§4) lets a 0.x version change anything, and a 0.1.0 that says
     breaking changes happened during development harms no reader.
   - **#1 and #2 also stay as they are.** They are automated updates merged as `build(deps):` before
     Dependabot's prefix was set, and they stay in 0.1.0's notes under Build System.
2. **Release notes record the engineering of the artifact.** They answer "what did the engineering
   of this artifact consist of", not "what changed for its users". This repository's reader is the
   dissertation's: a committee, a reviewer, someone reproducing it.
   - **Shown: any change to behaviour, reproducibility or the recorded reasoning.** That is `feat`,
     `fix`, `perf`, `refactor`, `test`, `ci`, `build`, `docs`, `revert` and `chore`. On this
     history every `chore` changed one of the three:
     - #58: repository hygiene;
     - #69: the documentation policy;
     - #71: the lint and type gates;
     - #91: the M1 dependency pass;
     - #161: the session protocol.
   - **Hidden: only noise.** That means `style`, and `deps`, the type reserved for automated
     dependency updates.
   - **Dependabot titles its PRs `deps: …`.** It uses `commit-message.prefix: deps`, with no scope.
     The `pr-title` job accepts `deps` only from `dependabot[bot]`, and the commit-msg hook does not
     list it, so no person or agent writes it. A deliberate dependency pass is `build(deps):` and
     shows.
   - **The reader of Keep a Changelog changes.** ADR 0002 (decision 9) adopts it, and it addresses
     "users and contributors". This decision names the reader as the dissertation's instead. The
     warning against dumping commit logs still holds: each entry is a reviewed PR title, one per
     change.
3. **An accepted ADR changes in two places only.** Once an ADR's status is no longer `proposed`, a
   change to it passes only if it:
   - **rewrites the status block**: the `- Status:` item and its continuation lines, which record
     acceptance, supersession and amendments; or
   - **appends to a final `## Amendments` section**, one item per amendment. Each item gives the
     date and its PR, and never edits an earlier one.

   What an amendment is for:
   - **Allowed:** it corrects a typo or a dead link, adds a confirmation or a cross-reference, or
     discloses something about the text.
   - **Not allowed:** changing a decision. That takes a new ADR that supersedes the old one.

   A proposed ADR may still change, since it records no decision yet.
4. **Edits made before this rule are disclosed, not undone.** Reverting them would be one more edit.
   - **ADR 0002** was accepted in #62. Its body was then edited by #84, #85, #87, #106, #144 and
     #146.
   - **ADR 0004** was accepted in #135. #148 edited decision 3.

   Each gets one amendment that says so and names the PRs. `git log -p` on the file shows every
   edit.
   - **ADR 0001 needs none.** It is still proposed (R3), so #68 and #127 edited a draft.
   - **ADRs 0003, 0005, 0006 and 0007** are as accepted.
5. **The divergence log is append-only, and a new row is checked.** A merged row never changes or
   moves, and IDs run in sequence. A new row must meet four conditions:
   - **It cites the qualification** in "What the qualification states": a section, page, figure,
     listing or table.
   - **Its rationale is substantive.** It is not empty, not a placeholder, and not a copy of another
     row's. It keeps at least twenty words once citations are removed. Every row from D-020 on has
     more than thirty.
   - **Its impact names where the dissertation changes**: a section, chapter, figure, listing,
     table or equation.
   - **A supersession is marked in a form the view can read.** That is `**Supersedes D-0NN**` for a
     whole row, or `**Supersedes part of D-0NN**` followed by the part.

   A heuristic cannot judge whether a rationale is right. It rejects the empty and the boilerplate,
   and review does the rest.
6. **Findings have their own home.**
   - **The three records:**
     - an ADR records a choice among options;
     - a divergence row records where the implementation departs from the qualification;
     - a finding records what building the platform showed that was not known beforehand, nor
       chosen.
   - **Why findings matter.** They are empirical results, which is what distinguishes a
     dissertation from a technical report (maintainer).
   - **One entry per finding, not per instance.** `docs/FINDINGS.md` holds them.
   - **The template.** Each entry gives:
     - the claim;
     - its instances and their evidence;
     - the mechanism;
     - what now fails if it recurs;
     - its limits;
     - where it lands in the dissertation.
   - **A divergence row cites a finding** that changes what the qualification claims.
7. **The research questions organize the record.**
   - **The map.** `docs/THESIS_MAP.md` maps each research question (§3.1) to two
     things:
     - the artifacts that answer it: code, tests, ADRs, findings, divergence rows and evaluation;
     - the dissertation section it belongs to.
   - **Coverage is checked.** Every divergence row, finding and ADR is placed in the map, and the
     record check fails on one that is not.
   - **What the map adds.** The qualification's section is already in each row's first column; 36
     of 37 rows cite one. The map adds the research question and the dissertation section.
8. **What holds now is generated.** `scripts/export_divergences.py` writes
   `docs/DIVERGENCES_IN_FORCE.md` from the log, and CI fails when it is
   stale. It lists:
   - the rows in force;
   - what each later row replaced, wholly or in part;
   - the gaps still open;
   - an index by qualification section.

   Rows up to D-037 state their supersessions in prose. Those rows never change, so the script
   reads their supersessions from one table, reviewed once.

## Consequences

- **Good.** The record's integrity is checked, not hoped for, and an edit to it is visible as an
  edit.
- **Good.** The dissertation can be written by walking the map and the view, section by section.
- **Good.** The notes show the test harness, the CI and supply chain, the build from the lock, and
  #144.
- **Bad.** A typo in an accepted ADR costs an amendment item instead of a one-character fix.
- **Bad.** The rationale check is a heuristic: it stops boilerplate, not a wrong argument. The M0
  rows it would reject stay as they are (decision 1). Where their reasoning matters, a new row or
  a finding restates it.
- **Bad.** The text of ADRs 0002 and 0004 stays edited. The amendments disclose the edits, they do
  not undo them.
- **Bad.** Three more documents. Two are checked for coverage, and the third is generated.

## Confirmation

- **Decision 2:** `tests/unit/test_release_config.py` reads three things:
  - `release-please-config.json`: hidden exactly `style` and `deps`;
  - `.github/dependabot.yml`: the `deps` prefix with no scope, in every ecosystem;
  - the `pr-title` job and the commit-msg hook: `deps` only from Dependabot.
- **Decisions 3, 5 and 7:** `scripts/check_record.py` and its unit tests, in the `record` CI job.
  It compares each file with the branch the PR merges into.
- **Decision 4:** the amendments themselves. Decision 3's check keeps them.
- **Decision 8:** `scripts/export_divergences.py --check`, in the same job.
- **Decisions 1 and 6:** no automated check.
  - GitHub keeps every edit of a PR body in its history, so a revision of one would be visible,
    though not prevented.
  - A reviewer reads `docs/FINDINGS.md` against its template.
