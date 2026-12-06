# Plan and status

## Current state

- Active milestone: M0 Baseline
- Active issue: #8 docs(repo): CONTRIBUTING, SECURITY, NOTICE, CODEOWNERS, templates
- Active branch: `docs/m0-community-files`
- Last merged PR: #58 chore(repo): repository hygiene (and Dependabot #1, certifi)
- Next action: squash-merge `docs/m0-community-files` when `ok` is green, squash-merge Dependabot #2
  (anyio) once its rebased `ok` is green, then branch `docs/m0-dissertation-context` for issue #9.
- Blocked on: nothing

A cold session starts with `/resume` (`.claude/commands/resume.md`) and ends with `/handoff`. This
block is updated as the last commit of every PR.

## Milestones

| Milestone | Status | Issues |
|---|---|---|
| M0 Baseline | in progress | #3 ✓ · #4 ✓ · #5 ✓ · #6 ✓ · #7 ✓ · #8 · #9 · #10 |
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
   protection, CodeQL default setup, Actions read/write and PR creation, and the `Protect main`
   ruleset (required `ok`, squash only, no force-push or deletion, 0 approvals).
3. ✓ Session-state protocol (#5, PR #56): this file, `/resume`, `/handoff`, working protocol in `CLAUDE.md`.
4. ✓ CI gate (#6, PR #57): `ci.yml` with `pr-title`, `lint` and `ok`.
5. → Merge the Dependabot security PRs: ✓ #1 certifi (critical GHSA-6q48-6c7w-9gw2);
   #2 anyio (critical GHSA-82r6-8w77-94w6, high GHSA-3w57-8xmc-8v26, medium GHSA-5p39-cfhj-2xmp).
6. ✓ Repository hygiene (#7, PR #58): `main.py` removed, `.env.example`, `.editorconfig`, `.gitattributes`,
   narrower Docker build context.
7. → Community files (#8); private vulnerability reporting enabled.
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
