# ADR 0002: Repository automation and the CI gate

- Date: 2026-12-06
- Status: accepted. Amended 2026-12-07: decision 4 records what #20 resolved, and decision 8
  adds releases (#21).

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
4. **Supply chain.** Actions are pinned to full commit SHAs and pre-commit hooks to frozen commit
   SHAs; CI installs with `uv sync --frozen`. Secret scanning with push protection is on, and
   gitleaks also runs before each commit (staged changes) and in CI over the full history.
   Dependabot alerts and security updates are on; `.github/dependabot.yml` limits Dependabot to
   security updates (uv, Actions, Docker, Compose, pre-commit), titled `fix(deps):`. Version
   updates happen in a dependency pass at the end of each milestone, as in wardlight. OpenSSF
   Scorecard scores `main` on every push and weekly, and publishes the result.
   - **CodeQL stays on default setup** (`extended` suite; Python and Actions). Considered: an
     advanced workflow, as in wardlight (rejected for now: the two are mutually exclusive, and an
     advanced workflow adds nothing here, because neither language needs a build step and no custom
     queries or path filters are planned; revisit if one is).
5. **Actions token:** read/write by default and allowed to create and approve PRs (release-please).
   Every workflow still declares its own minimal `permissions`.
6. **License:** MIT for the code (unchanged). The qualification text is CC BY 4.0 and is credited
   in `NOTICE`.
7. **Merging:** the agent squash-merges its own PRs once `ok` is green. The maintainer reviews
   asynchronously and can revert. Escalation rules are in `CLAUDE.md`.
8. **Releases: release-please**, from the Conventional Commit history. The manifest starts at
   `0.0.0`, so the first release is 0.1.0, the version `pyproject.toml` already carries. The release
   PR writes `CHANGELOG.md` and bumps `pyproject.toml` and `uv.lock`. **Merging it is the
   maintainer's call**, because a release is published. The release PR is opened with
   `GITHUB_TOKEN`, so GitHub holds its CI run until the maintainer approves it ("Approve and run
   workflows"); that approval is the human gate before a release, and the agent does not give it.
   The `plan` job checks a release PR like `main` and skips release merges when finding the last
   merged PR: release-please rewrites its branch, so the PR cannot carry a PLAN.md commit, and a
   release changes nothing PLAN.md records.
   - Considered: tagging by hand (rejected: the changelog would be rewritten by hand from a history
     that Conventional Commits already describe); publishing an image on release, as wardlight does
     (not needed: the prototype runs from source with Compose); dispatching CI on the release branch,
     as #85 first did (rejected: those checks are not associated with the PR, so they cannot satisfy
     the required `ok`, which the first release PR, #86, showed); a personal access token or GitHub
     App for release-please, so the PR runs CI without approval (rejected for now: a long-lived
     secret to skip a click the maintainer makes before releasing anyway).

## Consequences

- Adding a CI job never needs a settings change: add it to `ok.needs`.
- Nobody can push to `main` directly, the maintainer included. If that is ever needed, add a bypass
  actor deliberately and record it here.
- Dependabot PR titles must pass `pr-title`; `.github/dependabot.yml` sets the `fix(deps):` prefix.
  A Dependabot PR still needs the post-merge PLAN.md commit before it can merge (`CLAUDE.md`).
- With version updates off, nothing bumps dependencies between milestone passes unless an advisory
  forces it.
