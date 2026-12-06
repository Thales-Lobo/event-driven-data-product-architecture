# ADR 0002: Repository automation and the CI gate

- Date: 2026-12-06
- Status: accepted

## Context and problem statement

One maintainer, plus an agent that works asynchronously through pull requests. `main` must stay
green and every change must be reviewable after the fact. The conventions mirror the maintainer's
other repository (wardlight, its ADR 0004), adapted to this project.

## Decisions

1. **One required check, `ok`.** It runs `if: always()`, depends on every other CI job, and fails if
   any of them failed.
   - Considered: requiring each job by name (rejected: every new job needs a settings change, and
     path-filtered or skipped jobs block merges).
2. **Ruleset `Protect main`** rather than classic branch protection. Changes need a PR with **0
   required approvals**; merges are squash only; history is linear; force-push and deletion are
   blocked; there are no bypass actors. Branches need not be up to date before merging.
   - Considered: one required approval (rejected: a solo maintainer could never merge); strict
     up-to-date branches (deferred: rebase churn on Dependabot PRs; it can be turned on at any time).
3. **Squash merges use the PR title**, so PR titles must be Conventional Commits. The `pr-title`
   job enforces it, which is also what release-please needs (#21).
4. **Supply chain.** Actions are pinned to full commit SHAs, and CI installs with `uv sync --frozen`.
   Dependabot alerts and security updates are on, as are secret scanning with push protection and
   CodeQL default setup (`extended` suite). Gitleaks, Scorecard and the choice between CodeQL default
   setup and an advanced workflow (they are mutually exclusive) are #20.
5. **Actions token:** read/write by default and allowed to create and approve PRs (release-please).
   Every workflow still declares its own minimal `permissions`.
6. **License:** MIT for the code (unchanged). The qualification text is CC BY 4.0 and is credited
   in `NOTICE`.
7. **Merging:** the agent squash-merges its own PRs once `ok` is green. The maintainer reviews
   asynchronously and can revert. Escalation rules are in `CLAUDE.md`.

## Consequences

- Adding a CI job never needs a settings change: add it to `ok.needs`.
- Nobody can push to `main` directly, the maintainer included. If that is ever needed, add a bypass
  actor deliberately and record it here.
- Dependabot PR titles must pass `pr-title`. After a rebase, Dependabot adopted `build(deps):` on its
  own; `.github/dependabot.yml` (#20) makes the prefix explicit.
