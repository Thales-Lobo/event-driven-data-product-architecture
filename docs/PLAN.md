# Plan and status

## Current state

- Active milestone: M2 Metadata standards
- Active issue: #37 products per reference period (ADR 0003), part 2 of 2
- Active branch: `feat/m2-products-per-period`
- Last merged PR: #92 feat!: Base Data and recalculation per reference period (#37, part 1)
- Next action: part 2 of #37 on branch `feat/m2-products-per-period` from `main`: key products
  `(product_id, reference_period, version)` with versions numbered per period; give product URIs,
  run ids and OpenLineage dataset versions the period; serve `/data-products/{id}/periods/{P}/...`
  and move the e2e paths there; project DCAT 3 as decision 8 says (series, a `dcat:Dataset` per
  period with `dct:temporal`, its revisions); replace `previous_product_version` with `version - 1`;
  add the divergence row superseding D-018; simplify CLAUDE.md's run-identifier rule. It closes #37.
- Blocked on: nothing.

This block is true at every moment (`CLAUDE.md`, working protocol): it is updated after every unit
of work, and a PR's last commit writes the state as it will be after that PR merges. `#N ✓` means
closed or merged; a bare `#N` means open. A cold session starts with `/resume`.

## Milestones

| Milestone | Status | Issues |
|---|---|---|
| M0 Baseline | **done** (2026-12-06) | #3 ✓ · #4 ✓ · #5 ✓ · #6 ✓ · #7 ✓ · #8 ✓ · #9 ✓ · #10 ✓ |
| M1 Quality and CI | **done** (2026-12-07) | #65 ✓ · #66 ✓ · #17 ✓ · #11 ✓ · #67 ✓ · #12 ✓ · #14 ✓ · #18 ✓ · #15 ✓ · #13 ✓ · #16 ✓ · #19 ✓ · #20 ✓ · #21 ✓ · #22 ✓ · #83 ✓ |
| M2 Metadata standards | active | #37 · #63 · #23 · #24 · #25 · #26 · #27 · #28 · #90 |
| M3 Pluggable ingestion | planned | #29 · #30 · #31 · #32 · #33 · #34 · #35 · #36 · #38 |
| M4 Observability | planned | #39 · #40 · #41 · #42 · #43 |
| M5 Security and resilience | planned | #44 · #45 · #46 · #47 · #48 · #49 · #50 · #51 |
| M6 Evaluation | planned | #52 · #53 · #54 · #64 · #55 |

Issues are the durable backlog (one per planned task, each in its GitHub milestone); this file is the
working state.

## M0 Baseline (done)

- Baseline audit recorded in #3 ✓; every finding links to the issue that tracks it.
- Repository configured (#4 ✓): squash-only, auto-delete branches, labels, milestones, Dependabot
  alerts and security updates, secret scanning and push protection, private vulnerability reporting,
  CodeQL default setup, Actions permissions, ruleset `Protect main` (required `ok`, 0 approvals).
- PRs: #56 ✓ session state · #57 ✓ CI gate · #58 ✓ hygiene · #59 ✓ community files · #60 ✓ qualification and
  `DISSERTATION_CONTEXT.md` · #61 ✓ `DIVERGENCE_LOG.md` (D-001..D-017) · #62 ✓ `ARCHITECTURE.md`,
  ADRs 0001–0002, `CLAUDE.md`.
- Dependabot security PRs #1 ✓ (certifi, critical) and #2 ✓ (anyio: critical, high and medium
  advisories) merged; no open Dependabot alerts remain.

## M1 Quality and CI (done)

Ordered so mechanical changes land before tests, and the at-least-once fix gets the integration
harness it needs.

1. #65 ✓ (#69 ✓) drop the generated Portuguese docs, English `docs/README.md` (R2).
2. #66 ✓ (#70 ✓) merge-time PLAN.md updates and continuous handoff, in `CLAUDE.md` and the commands.
3. #17 ✓ (#71 ✓) ruff format and broader rules, mypy for `scripts/` (mechanical, no behavior change).
4. #11 ✓ (#72 ✓) pytest scaffold with a coverage gate; a `test` job joins `ok.needs`.
5. #67 ✓ (#73 ✓) `plan` CI job: PLAN.md must agree with GitHub issue and PR state.
6. #12 ✓ (#74 ✓) domain unit tests (no I/O).
7. #14 ✓ (#75 ✓) version-aware rule registry `(rule_id, rule_version)`, with unit tests.
8. #18 ✓ (#76 ✓) image built from `uv.lock` (`uv sync --frozen`).
9. #15 ✓ (#77 ✓) integration tests with testcontainers (Postgres, Kafka).
10. #13 ✓ (#78 ✓) **at-least-once fix** (priority high), proven by an integration test that fails on today's
    code.
11. #16 ✓ (#79 ✓) compose end-to-end harness and GDP propagation test. Its scenario holds under both
    latest-wins and per-period semantics (maintainer, 2026-12-06): two 2026-01 readings, then a
    revised 2026-01 industrial reading; the February reading is not used. #63 extends it.
12. #19 ✓ (#80 ✓) full CI: every job behind `ok`, and the `test` job on Python 3.14 and 3.12.
13. #20 ✓ in three PRs: the `docs` job, markdownlint and lychee (#81 ✓); pre-commit hooks with
    gitleaks and zizmor (#82 ✓); Dependabot security updates, Scorecard, badges, and CodeQL kept on
    default setup (#84 ✓, ADR 0002).
14. #21 ✓ (#85 ✓, #87 ✓) release-please; release PRs are the maintainer's to approve and merge, and
    the `plan` job checks them like `main` (ADR 0002, decision 8).
15. #22 ✓ in two PRs: `TESTING.md` and `DEPENDENCIES.md` (#88 ✓); `DEPLOYMENT.md` out of the README (#89 ✓).
16. #83 ✓ (#91 ✓) dependency pass: the Python lock, setup-uv, the base image by digest, Compose
    images within their major; the majors go to #90.

## M2 work queue

Ordering approved by the maintainer (2026-12-06).

1. #37 products per reference period (ADR 0003): first, so CloudEvents, JSON Schemas and SDMX are
   written once against the final key. In two PRs, cut by entity so no intermediate `main` has
   colliding identifiers: #92 ✓ Base Data and recalculation per period, with the inverted
   period-mixing case end to end, the demo and the reset (D-021); then products per period and the
   DCAT 3 series.
2. #63 end-to-end retroactive-correction test: extends the e2e test from #16 ✓, not a second harness.
3. #23 standards ADR, then #24 CloudEvents, #25 JSON Schemas, #27 SDMX/DDI, #26 ODPS/ODCS, #28 SPEC.
4. #90 dependency pass at the end of the milestone, with the image majors carried over from M1.

## Requests for the maintainer

Batched; work continues on everything that does not depend on them (approved by the maintainer,
2026-12-06).

| # | Request | Needed for | Status |
|---|---|---|---|
| R1 | Reference-period semantics and retroactive corrections (#37, D-010) | M2 | **decided** 2026-12-06: per-period products; ADR 0003, D-018; implemented in #37, tested in #63, evaluated in #64 |
| R2 | Untracked Portuguese guide `docs/arquitetura-e-metadados.{html,pdf}` and `docs/README.md` | — | **decided** 2026-12-06: deleted, rendered docs ignored, English `docs/README.md` (#65 ✓, #69 ✓) |
| R3 | Review ADR 0001 (pre-M0 architecture, recorded retroactively). Status set to `proposed`; a 15-line summary was re-sent on 2026-12-06 after the first was not seen | — | open, not blocking |
| R4 | First release PR #86 (0.1.0, `CHANGELOG.md` and the manifest only): approve its held CI run ("Approve and run workflows"), then merge when ready. The agent may not approve it | — | open, not blocking |

## Pointers

- Specification: [`DISSERTATION_CONTEXT.md`](DISSERTATION_CONTEXT.md) (distilled) and
  [`thesis/qualification.pdf`](thesis/qualification.pdf).
- Departures from the qualification: [`DIVERGENCE_LOG.md`](DIVERGENCE_LOG.md).
- Architecture: [`ARCHITECTURE.md`](ARCHITECTURE.md). Decisions: [`adr/`](adr/) — 0001 baseline
  architecture (proposed) · 0002 repository automation · 0003 reference periods.
