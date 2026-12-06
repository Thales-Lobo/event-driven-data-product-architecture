# Plan and status

## Current state

- Active milestone: M0 Baseline
- Active issue: #5 docs(plan): session-state protocol (PLAN.md, /resume, /handoff)
- Active branch: `docs/m0-session-state`
- Last merged PR: none yet (M0 starts from `301ebc6`)
- Next action: open the PR for `docs/m0-session-state`, squash-merge it once mergeable, then branch
  `ci/m0-ci-gate` and add `.github/workflows/ci.yml` (issue #6).
- Blocked on: nothing

A cold session starts with `/resume` (`.claude/commands/resume.md`) and ends with `/handoff`. This
block is updated as the last commit of every PR.

## Milestones

| Milestone | Status | Issues |
|---|---|---|
| M0 Baseline | in progress | #3 ✓ · #4 · #5 · #6 · #7 · #8 · #9 · #10 |
| M1 Quality and CI | planned | #11 · #12 · #13 · #14 · #15 · #16 · #17 · #18 · #19 · #20 · #21 · #22 |
| M2 Metadata standards | planned | #23 · #24 · #25 · #26 · #27 · #28 |
| M3 Pluggable ingestion | planned | #29 · #30 · #31 · #32 · #33 · #34 · #35 · #36 · #37 · #38 |
| M4 Observability | planned | #39 · #40 · #41 · #42 · #43 |
| M5 Security and resilience | planned | #44 · #45 · #46 · #47 · #48 · #49 · #50 · #51 |
| M6 Evaluation | planned | #52 · #53 · #54 · #55 |

Issues are the durable backlog (one per planned task, each in its GitHub milestone); this file is the
working state.

## M0 work queue

1. ✓ Baseline audit, recorded in #3 with a link from every finding to the issue that tracks it.
2. ✓ Repository configuration (#4) via `gh`: squash-only merges, auto-delete branches, description,
   topics, labels, milestones M0–M6, Dependabot alerts and security updates, secret scanning and push
   protection, CodeQL default setup, Actions read/write and PR creation. **Pending:** the `main`
   ruleset, created right after the CI gate merges (it requires the `ok` check).
3. → Session-state protocol (#5): this file, `/resume`, `/handoff`, working protocol in `CLAUDE.md`.
4. CI gate (#6): `ci.yml` with `lint` and `ok`; then the `Protect main` ruleset.
5. Merge the Dependabot security PRs once CI runs on them: #1 certifi (critical GHSA-6q48-6c7w-9gw2)
   and #2 anyio (critical GHSA-82r6-8w77-94w6, high GHSA-3w57-8xmc-8v26, medium GHSA-5p39-cfhj-2xmp).
6. Repository hygiene (#7).
7. Community files (#8).
8. `DISSERTATION_CONTEXT.md`, `DIVERGENCE_LOG.md`, qualification tracked (#9).
9. `ARCHITECTURE.md`, ADRs, `CLAUDE.md` refresh (#10); `Next action` set to the first M1 task.

## Requests for the maintainer

Batched; work continues on everything that does not depend on them.

| # | Request | Needed for | Status |
|---|---|---|---|
| R1 | Decide reference-period semantics and retroactive corrections (#37): per-period products, or latest-wins documented as a simplification | M3 | open |
| R2 | `docs/README.md` and `docs/arquitetura-e-metadados.{html,pdf}` (Portuguese guide) are untracked and were left as they are: commit them, move them, or keep them local? | M0 | open |

## Pointers

- Specification: [`DISSERTATION_CONTEXT.md`](DISSERTATION_CONTEXT.md) (distilled) and
  [`thesis/qualification.pdf`](thesis/qualification.pdf).
- Departures from the qualification: [`DIVERGENCE_LOG.md`](DIVERGENCE_LOG.md).
- Decisions: [`adr/`](adr/).
