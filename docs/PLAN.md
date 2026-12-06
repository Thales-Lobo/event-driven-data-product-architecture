# Plan and status

## Current state

- Active milestone: M1 Quality and CI
- Active issue: #17 chore: ruff format, broader ruff rules, mypy strict for scripts and tests
- Active branch: none
- Last merged PR: #62 docs: ARCHITECTURE.md, ADRs 0001-0002 and CLAUDE.md refresh (closes M0)
- Next action: branch `chore/m1-ruff-baseline` from `main`; run `uv run ruff format .`; add
  `[tool.ruff.lint] select = ["E", "W", "F", "I", "B", "UP", "SIM", "RUF", "EXE"]` to `pyproject.toml`
  and fix the findings without changing behavior; fix the 10 `mypy` errors in
  `scripts/validate_standards.py`; change the CI `lint` job to run `ruff format --check .`,
  `ruff check .` and `mypy src scripts`; open the PR closing #17.
- Blocked on: nothing (R1 blocks only #37 in M3).

A cold session starts with `/resume` (`.claude/commands/resume.md`) and ends with `/handoff`. This
block is updated as the last commit of every PR.

## Milestones

| Milestone | Status | Issues |
|---|---|---|
| M0 Baseline | **done** (2026-12-06) | #3 ✓ · #4 ✓ · #5 ✓ · #6 ✓ · #7 ✓ · #8 ✓ · #9 ✓ · #10 ✓ |
| M1 Quality and CI | next | #11 · #12 · #13 · #14 · #15 · #16 · #17 · #18 · #19 · #20 · #21 · #22 |
| M2 Metadata standards | planned | #23 · #24 · #25 · #26 · #27 · #28 |
| M3 Pluggable ingestion | planned | #29 · #30 · #31 · #32 · #33 · #34 · #35 · #36 · #37 · #38 |
| M4 Observability | planned | #39 · #40 · #41 · #42 · #43 |
| M5 Security and resilience | planned | #44 · #45 · #46 · #47 · #48 · #49 · #50 · #51 |
| M6 Evaluation | planned | #52 · #53 · #54 · #55 |

Issues are the durable backlog (one per planned task, each in its GitHub milestone); this file is the
working state.

## M0 Baseline (done)

- Baseline audit recorded in #3; every finding links to the issue that tracks it.
- Repository configured (#4): squash-only, auto-delete branches, labels, milestones, Dependabot
  alerts and security updates, secret scanning and push protection, private vulnerability reporting,
  CodeQL default setup, Actions permissions, ruleset `Protect main` (required `ok`, 0 approvals).
- PRs: #56 session state · #57 CI gate · #58 hygiene · #59 community files · #60 qualification and
  `DISSERTATION_CONTEXT.md` · #61 `DIVERGENCE_LOG.md` (D-001..D-017) · #62 `ARCHITECTURE.md`,
  ADRs 0001–0002, `CLAUDE.md`.
- Dependabot security PR #1 (certifi, critical) merged.

## M1 work queue

Ordered so mechanical changes land before tests, and the at-least-once fix gets the integration
harness it needs.

1. #17 ruff format and broader rules, mypy for `scripts/` (mechanical, no behavior change).
2. #11 pytest scaffold with a coverage gate; a `test` job joins `ok.needs`.
3. #12 domain unit tests (no I/O).
4. #14 version-aware rule registry `(rule_id, rule_version)`, with unit tests.
5. #18 image built from `uv.lock` (`uv sync --frozen`).
6. #15 integration tests with testcontainers (Postgres, Kafka).
7. #13 **at-least-once fix** (priority high), proven by an integration test that fails on today's
   code.
8. #16 compose end-to-end GDP propagation test.
9. #19 full CI (format, tests, e2e, docker build).
10. #20 gitleaks, markdownlint, lychee, pre-commit, Dependabot config, Scorecard, CodeQL choice.
11. #21 release-please.
12. #22 TESTING, DEPENDENCIES and DEPLOYMENT docs.

Pending from M0: Dependabot #2 (anyio; critical GHSA-82r6-8w77-94w6, high GHSA-3w57-8xmc-8v26,
medium GHSA-5p39-cfhj-2xmp) never rebased after two `@dependabot rebase` requests;
`@dependabot recreate` was requested. Squash-merge it when its `ok` is green.

## Requests for the maintainer

Batched; work continues on everything that does not depend on them.

| # | Request | Needed for | Status |
|---|---|---|---|
| R1 | Decide reference-period semantics and retroactive corrections (#37, D-010): per-period products, or latest-wins documented as a simplification | M3 | open |
| R2 | `docs/README.md` and `docs/arquitetura-e-metadados.{html,pdf}` (Portuguese guide) are untracked and were left as they are: commit them, move them, or keep them local? | — | open |
| R3 | Review ADR 0001, which records the pre-M0 architecture retroactively; reject any decision you disagree with | M1 | open |

## Pointers

- Specification: [`DISSERTATION_CONTEXT.md`](DISSERTATION_CONTEXT.md) (distilled) and
  [`thesis/qualification.pdf`](thesis/qualification.pdf).
- Departures from the qualification: [`DIVERGENCE_LOG.md`](DIVERGENCE_LOG.md).
- Architecture: [`ARCHITECTURE.md`](ARCHITECTURE.md). Decisions: [`adr/`](adr/) — 0001 baseline
  architecture · 0002 repository automation.
