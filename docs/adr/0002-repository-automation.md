# ADR 0002: Repository automation and the CI gate

- Date: 2026-12-06
- Status: accepted. Amended 2026-12-07: decision 4 records what #20 resolved, decision 8 adds
  releases (#21), and decision 9 names the authority behind each convention, adopts MADR 4's
  confirmation, and records the OpenSSF Scorecard posture (#97). Amended 2026-12-09: decision 8
  records the maintainer's choice in #104. Superseded in part by
  [ADR 0008](0008-the-record-changes-only-forward.md) (2026-12-11): decision 4's Dependabot title,
  and the reader of decision 9's changelog.

## Context and problem statement

One maintainer, plus an agent that works asynchronously through pull requests. `main` must stay
green and every change must be reviewable after the fact. Each convention below is justified on its
own merits or by the specification that defines it (decision 9).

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
   updates happen in a dependency pass at the end of each milestone (#83, #90): every bump is then
   checked against the advisory database and tested in one deliberate change, rather than arriving
   as a stream of PRs that each need the post-merge PLAN.md commit. OpenSSF Scorecard scores `main`
   on every push and weekly, and publishes the result.
   - **CodeQL stays on default setup** (`extended` suite; Python and Actions). Considered: an
     advanced workflow (rejected for now: the two are mutually exclusive, and an
     advanced workflow adds nothing here, because neither language needs a build step and no custom
     queries or path filters are planned; revisit if one is).
5. **Actions token:** read/write by default and allowed to create and approve PRs (release-please).
   Every workflow still declares its own minimal `permissions`.
6. **License:** MIT for the code (unchanged). The qualification text is CC BY 4.0 and is credited
   in `NOTICE`.
7. **Merging:** the agent enables auto-merge (squash) on its own PRs once their merge-time PLAN.md
   commit is pushed, and GitHub merges each when `ok` is green; the repository allows auto-merge
   (2026-12-08). The maintainer reviews asynchronously and can revert. Escalation rules are in
   `CLAUDE.md`.
   - Considered: merging by hand once `ok` is green (rejected: the agent has to wait on CI, and
     waiting by polling contradicts the platform's own claim; `CONTRIBUTING.md`, Waiting).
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
     that Conventional Commits already describe); publishing a container image on release (not
     needed: the prototype runs from source with Compose); dispatching CI on the release branch, as
     #85 first did (rejected: those checks are not associated with the PR, so they cannot satisfy
     the required `ok`, which the first release PR, #86, showed); a personal access token or GitHub
     App for release-please, so the PR runs CI without approval (rejected for now: a long-lived
     secret to skip a click the maintainer makes before releasing anyway).
   - Decided in #104 (maintainer, 2026-12-09). **The approval stays the gate**: before merging,
     the maintainer approves the held run on the release PR's current head, since a push to
     `main` rewrites the branch and holds a new run. No GitHub App token: it would be the better
     credential than a personal access token, but this project releases rarely, and that is no
     reason to keep a private key in a public repository's secrets. Revisit if releases become
     routine. **PLAN.md never names a release PR**: release-please owns it, and its number changes
     with every release, so a bare `#N` would assert an open PR that the release merge then
     contradicts, turning `main` red. The `plan` job rejects any release PR number in PLAN.md.
9. **Every convention cites the authority that defines it**, never another repository: a reader
   of this one needs the specification, not a precedent (#97).

   | Convention | Authority | How it applies here |
   |---|---|---|
   | Commit messages, PR titles | [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/) | Types, scopes by layer, `!` for a breaking change; the `pr-title` job checks the title that becomes the squash commit |
   | Version numbers | [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html) | Major version zero is initial development (§4), so `bump-minor-pre-major` keeps a breaking change at a minor bump before 1.0 |
   | Changelog | [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/) | Generated by release-please, grouped by kind. Keep a Changelog warns against dumping commit logs into a changelog; here each entry is a reviewed PR title, one per change |
   | Decision records | [MADR 4.0](https://adr.github.io/madr/) | Context, drivers, options, decision and consequences, plus the confirmation below |
   | Repository and supply-chain security | [OpenSSF Scorecard](https://scorecard.dev/) checks | Scored on every push to `main` and weekly; the posture is below |
   | Vulnerability disclosure | GitHub private vulnerability reporting | `SECURITY.md` |

   Where the current practice is better than this repository's starting point, it goes further:
   - **Confirmation (MADR 4).** Every ADR from 0004 on states how compliance is confirmed: the
     test, CI job or check that fails when the decision is broken. ADRs 0001–0003 gain the section
     when they are next amended; ADR 0003's confirmation is already the tests of #92, #93 and #94.
     A structural claim that no check enforces is a description, and this repository's claims are
     the dissertation's evidence. This ADR's own confirmation is in the next section.
   - **A stated Scorecard posture.** The score is on the README badge, so every check below the
     maximum is either fixed or a decision recorded here. On 2026-12-07 (Scorecard v5.7.0) the
     score is 7.5:
     - *Code-Review* 0 and *Branch-Protection* 3 follow from decisions 2 and 7: one maintainer,
       no required approval, and the agent merges its own PRs on a green `ok` for asynchronous
       review. Raising them needs a second human reviewer, which a solo dissertation does not have.
     - *CII-Best-Practices* 0: the [OpenSSF Best Practices](https://www.bestpractices.dev/) badge
       is a self-certification that only the maintainer can file. Most "passing" criteria are met
       already (license, documented build and tests, CI, a vulnerability reporting process,
       static analysis); release notes follow the first release. Requested from the maintainer.
     - *Fuzzing* 0: not adopted. The platform parses no untrusted binary format, and every input
       crosses a Pydantic model with `extra="forbid"`. Property-based tests of those models would
       be the closer fit; #103 measures the suite's adequacy first.
     - *Signed-Releases* and *Packaging* are not scored: a release publishes a tag and notes, no
       artifact (decision 8). An artifact, if one is ever published, is signed and attested.
     - *Contributors* 0: one maintainer by design (`CONTRIBUTING.md`).

## Confirmation

- Decision 1: `ok` is the ruleset's only required check, and `ok.needs` lists every job
  (`.github/workflows/ci.yml`).
- Decision 3: the `pr-title` job rejects a PR title that is not a Conventional Commit.
- Decision 4: the `hooks` job (pre-commit, gitleaks over the full history, zizmor on the
  workflows) and the Docker build's `uv sync --frozen` fail the build; the Scorecard workflow
  reports the rest.
- Decision 7: GitHub refuses `gh pr merge --auto` while the repository's `allow_auto_merge` is off,
  and an auto-merge waits for the ruleset's required `ok`.
- Decision 8: `scripts/check_plan_sync.py` and its unit tests, for release PRs, release merges,
  and a release PR named in PLAN.md.
- Decision 9: no automated check; a reviewer reads each convention's comment or ADR entry.

## Consequences

- Adding a CI job never needs a settings change: add it to `ok.needs`.
- Nobody can push to `main` directly, the maintainer included. If that is ever needed, add a bypass
  actor deliberately and record it here.
- Dependabot PR titles must pass `pr-title`; `.github/dependabot.yml` sets the `fix(deps):` prefix.
  A Dependabot PR still needs the post-merge PLAN.md commit before it can merge (`CLAUDE.md`).
- With version updates off, nothing bumps dependencies between milestone passes unless an advisory
  forces it.

## Amendments

- 2026-12-11 (#171): **Disclosure** ([ADR 0008](0008-the-record-changes-only-forward.md),
  decision 4). This ADR was accepted in #62 on 2026-12-06. Before ADR 0008 made an accepted body
  immutable, six PRs edited this one in place, so the text above is not the text accepted in #62:
  - #84, decision 4: the supply chain as #20 resolved it;
  - #85, decision 8: releases;
  - #87, decision 8: the release PR's CI is held for the maintainer's approval instead of
    dispatched;
  - #106, the context and decisions 4 and 9: the conventions had been justified by another
    repository, and each is now justified on its merits or by the authority that defines it;
  - #144, decision 7 and its confirmation: merging by auto-merge instead of by hand;
  - #146, decision 8 and its confirmation: the maintainer's choice in #104.

  The status lines name the amendments of #84, #85, #106 and #146. Those of #87 and #144 were not
  named anywhere in this file. `git log -p --follow` on this file shows each edit.
