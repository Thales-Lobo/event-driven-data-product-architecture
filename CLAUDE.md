# Event-Driven Data Product Platform

Reference implementation for a Master's dissertation at IME-USP (Data Mesh,
active metadata, event-driven control plane). This is an academic prototype:
clarity and traceability matter more than raw performance.

**Start here:** `docs/PLAN.md` (current state and next action), then
`docs/DISSERTATION_CONTEXT.md` (the specification, distilled from
`docs/thesis/qualification.pdf`; open the PDF only for a specific section).
Departures from the qualification go in `docs/DIVERGENCE_LOG.md`; design and
decisions are in `docs/ARCHITECTURE.md` and `docs/adr/`.

## Commands

```bash
uv sync                                                   # host-side deps (scripts)
uv run pre-commit install                                 # once: hooks on commit and push (the CI hooks job)
python3 scripts/check_session.py                          # what an unclean stop left (/resume's first step)
docker compose up --build -d                              # start full stack
docker compose build --no-cache api orchestrator catalog  # REQUIRED after src/ changes
uv run python scripts/trigger_demo.py                     # end-to-end demo
uv run python scripts/validate_standards.py               # published docs are valid RDF
uv run python scripts/export_schemas.py                   # write a newly declared schema version
uv run python scripts/export_vocabulary.py                # rewrite docs/vocab.ttl after an edp: term change
uv run python scripts/export_divergences.py               # rewrite docs/DIVERGENCES_IN_FORCE.md after a new row
uv run python scripts/progress.py --write --pr N          # the progress view, in PR N's merge-time commit
uv run ruff format --check . && uv run ruff check . && uv run mypy src scripts tests  # CI lint
uv run pytest -m unit                                    # fast, no Docker
uv run pytest -m "unit or integration" --cov            # CI test job + gate (Docker)
uv run pytest -m e2e                                     # against the running stack
python3 scripts/metrics_ledger.py table coverage          # a measure over time (docs/evaluation/metrics.csv)
```

## Critical: rebuild after changes

`src/` is copied into the Docker image at build time — it is NOT bind-mounted.
Editing any file under `src/` (including `logging_config.json`) or
`docker-compose.yml` has NO effect until you rebuild:

```bash
docker compose down && docker compose build --no-cache api orchestrator catalog && docker compose up -d
```

If behavior doesn't match the code you just wrote, this is almost always why.
**Forgetting `catalog` (or any one of the three) silently leaves a stale image
running** — compose reuses an existing image rather than rebuilding it.

## Architecture rules (non-negotiable)

DDD layering with a strict dependency direction. Violating it defeats the whole
point of the dissertation's structural argument:

- `domain/` imports ONLY pydantic + stdlib. Never SQLAlchemy, never aiokafka.
- `infrastructure/` knows persistence/messaging, never business rules.
- `application/` is the only inner layer that may import both domain and infrastructure.
- `api/`, `orchestrator/` and `catalog/` import `application`, never the reverse. They are
  composition roots: they may wire any inner layer, and never import one another.
- `adapters/standards/` holds the outbound projections onto external vocabularies
  (DCAT/PROV/schema.org/OpenLineage). It may import `domain`, never
  `infrastructure`. **Standards live at the boundary, never in the domain**: `domain/`
  imports none and names none, and that must stay true.
- The architecture is general, and a public institution's case is where it is validated, on public data and
  without the institution taking part (D-051, D-052). A term of one
  country, one sector or the case study never enters `domain/`; `Law` is the one exception (#214).

**Three processes, one image, three planes:**

| Container | Plane | Kafka | HTTP | Writes |
|---|---|---|---|---|
| `api` | ingestion | produces only | serves | yes |
| `orchestrator` | control | consumes; produces `data_product.recalculated` | none (metrics port only) | yes |
| `catalog` | publication | **none at all** | serves | never |

The API container must never consume Kafka; the orchestrator must never serve
the platform's HTTP API; the catalog must never write and must keep zero Kafka
dependency. Merging any two (e.g. running the consumer inside FastAPI's
lifespan, or serving reads from `api`) breaks the core claim of the
dissertation. `tests/unit/test_architecture.py` fails on an import that breaks
the layering or a plane rule.

## Domain invariants

- Base Data and Data Product records are **immutable and versioned**. Never
  `UPDATE` a row — always INSERT a new version.
- `DataProductMetadata.composition_lineage` requires `min_length=1`. A product
  cannot exist without declaring which exact upstream versions produced it.
- A product is under every law its inputs are under, except those in `laws_not_inherited`, each with
  its reason (ADR 0011). The control plane derives both; never let a definition drop a law silently.
- All metadata models use `extra="forbid"`. Validation is computational
  governance, not decoration — do not relax it for convenience.
- Publish Kafka events only AFTER the DB commit succeeds.
- Kafka messages are keyed by entity id to preserve per-entity ordering.
- Events are thin: a version's key and its time, never its value or lineage (D-029). They travel
  as structured CloudEvents whose `id` is derived from that key; the envelope lives in
  `adapters/standards/cloudevents.py`, never in `domain/` (ADR 0007).
- Every write is closed; a reader of another plane's output is open (ADR 0005, `docs/SPEC.md`): it
  discards unknown members (`json_schema.read_open`), validates known ones strictly, and refuses an
  unknown major `dataschema`. Never relax a domain model to get this.
- The orchestrator commits offsets only after successful processing
  (at-least-once). Do not enable auto-commit. A failed event is retried in place
  (seek back, pause), never skipped: see `infrastructure/kafka_consumer.py`.
- Ordering on the write path is **commit -> Kafka -> OpenLineage**. Kafka events
  are control-plane facts the platform depends on; lineage is descriptive and
  emitted last, fail-open. Lineage must never be able to break the data path.
- Run identifiers are derived, never random: a run URI is a pure function of the
  version's key `(entity_id, reference_period, version)` (ADR 0003), and its OpenLineage
  `runId` is that URI's UUIDv5. Without the period, January and February v1 would share a
  run. Re-emitting lineage for an existing version must stay idempotent.

## Conventions

- Python 3.14 (`.python-version`, used by uv, CI and the Dockerfile; the package supports
  3.12+, and the CI `test` job runs on both), managed with `uv`. Never `pip install` directly.
- 100% type annotations. `from __future__ import annotations` at the top.
- **Docstrings and code comments in English only**, even though project
  discussion happens in Portuguese.
- Documentation is Markdown only, and English docs are canonical. Never commit rendered
  HTML or PDF under `docs/` (ignored); `docs/thesis/qualification.pdf` is the one exception.
- Comments explain the "why" (the architectural decision), not the "what".
- Business rules go in the `application/business_rules.py` registry, keyed by
  `(rule_id, rule_version)`. Metadata stores the rule id and version, never the formula
  itself. Never change a registered version's formula: register a new version.
- New source formats: add a connector class under `adapters/sources/` and
  register it in `registry.py`. Nothing else should need to change.

## Working protocol

State lives in git, never in conversation context: the `Current state` block of `docs/PLAN.md`.
The maintainer reads it directly, before any `/resume`, and autocompact (~400k tokens) can land
between any two steps, so it must be true at every moment:

- **Continuous handoff.** After every discrete unit of work (commit, issue filed, PR opened, CI
  result, merge), update `Current state` before starting the next one; on a branch, commit and push
  it. `Next action` is one sentence a cold reader can execute. `/handoff` is this routine, run
  explicitly; `/resume` starts a session.
- **An unclean stop is harmless.** A session can be cut off between any two tool calls (the usage
  limit is enforced outside it), so the stop is made recoverable, not prevented, as the consumer's
  crash is. The working tree is never left dirty between units: commit locally as soon as a change
  is coherent, with a Conventional Commit when the unit is done and `wip: <what remains>` when it
  is not. A `wip:` commit is never pushed (the pre-push hook refuses it): finish the unit, then
  reword it, or fold it into Conventional Commits with `git reset --soft`. Create a branch with
  `git switch --no-track -c <branch> origin/main`, and commit it as `Active branch` at once.
  `/resume` runs `scripts/check_session.py` first. No hook commits on a stop: none is known to fire
  when a usage limit cuts a session off (#182).
- **Merge-time state.** A PR's last commit, pushed just before merging, writes the state as it will
  be after the merge: `Last merged PR` is this PR, the issues it closes are ticked, `Active branch`
  is none, `Next action` is the next task, and `scripts/progress.py --write --pr N` has rewritten the
  progress in PLAN.md, the README and `docs/progress/`. Then `gh pr merge --auto --squash`: GitHub merges once
  `ok` is green on that commit, and work moves to the next unit without waiting.
- **Closing a milestone.** The PR that marks it done in PLAN.md appends its measures to
  `docs/evaluation/metrics.csv` (the commands are in `docs/evaluation/README.md`); the `record` job
  fails otherwise. Rows are only added. A threat to validity goes into `docs/evaluation/THREATS.md` in
  the PR that raises it.
- **Never poll.** No sleep loops on `gh pr view`, an endpoint or a table: block on the event, with
  a bound, and only when the next task needs the result (`CONTRIBUTING.md`, Waiting).
- **Changes outside your own PRs** (merging a Dependabot PR, closing an issue by hand, a maintainer
  decision) go into PLAN.md at once: on the active branch, or in a `docs(plan)` PR merged straight
  away.
- In PLAN.md, `#N ✓` means closed or merged and a bare `#N` means open. The `plan` CI job
  (`scripts/check_plan_sync.py`) enforces all of this against GitHub.

- Branches `<type>/m<N>-<slug>` (e.g. `feat/m2-cloudevents-envelope`). Never commit to `main`
  (the ruleset enforces it); never force-push a shared branch.
- Conventional Commits scoped by layer or module (`feat(domain):`, `fix(orchestrator):`,
  `docs(adr):`, `test(connectors):`, `ci:`, `build(deps):`). One concern per commit.
- One PR per logical unit (aim for under ~400 changed lines), opened with `gh pr create`. Body: what
  changed, why, `Closes #N`, how it was verified, divergence-log entries, follow-ups. Auto-merge
  (squash) once the merge-time PLAN.md commit is pushed.
- An architecturally significant PR (an ADR, an invariant, a plane boundary, the metadata model or
  its standards projections, the write path, the event contracts, the evaluation) also has a section
  **What I need to understand to defend this**, written for the maintainer: the claim it supports,
  the trade-off and the alternative a committee would raise, the evidence, and where it lands in
  the dissertation.
- Every planned task is a GitHub issue in its milestone (M0–M6).
- Architectural decisions get an ADR in `docs/adr/NNNN-title.md` (MADR 4): options, recommendation,
  proceed, and a Confirmation section naming the test or check that fails when the decision is
  broken. The maintainer may reject it in PR review. Never edit an accepted ADR's body: a new ADR
  supersedes it, and only the old one's status block changes; a typo, dead link or disclosure is
  appended to its final `## Amendments` section (ADR 0008).
- The record changes only forward (ADR 0008): never rewrite a merged PR's title or body, a commit
  message or a divergence row so that release notes or a summary read better. Correct a factual
  error with a comment, an amendment or a new row.
- A convention is justified on its merits or by the authority that defines it (Conventional
  Commits, Semantic Versioning, Keep a Changelog, MADR, OpenSSF, the relevant data standard),
  never by another repository (ADR 0002, decision 9).
- Anything that extends, refines, contradicts or concretizes the qualification gets an entry in
  `docs/DIVERGENCE_LOG.md` (append-only), cited in the PR body. Its rationale says why in twenty
  words of its own; the `record` job checks rows and accepted ADRs against the base (ADR 0008).
- An empirical result of building the platform (not a choice) is a finding in `docs/FINDINGS.md`,
  one entry per finding. Every ADR, divergence row and finding is placed in `docs/THESIS_MAP.md`
  under its research question and dissertation section; the `record` job fails otherwise.
- A claim the dissertation will make (contribution, novelty, limitation, conformance) is a row in
  `docs/evaluation/CLAIMS.md`, in the PR that first makes it. A changed claim or status needs a line
  under its `Changes`, and a row is never removed (`scripts/check_claims.py`, in the `record` job).
- Every behavioral change ships with a test. Dependencies via `uv` only, each justified in the PR.
- Escalate (issue labeled `needs:maintainer`, noted under `Blocked on`, do not proceed) only when a
  change would break an invariant above, a decision materially alters the dissertation's argument,
  an action is irreversible (force-push, history rewrite, deleting settings or data), or CI fails
  for a reason that cannot be fixed without guessing the maintainer's intent.

## Gotchas

- `data/*.csv` and `data/*.txt` must not be empty — connectors raise
  `ValueError` and the API returns a 500 that looks unrelated.
- `monthly_gdp` needs BOTH dependencies ingested at least once, otherwise the
  orchestrator skips it (by design — no silent zeros; counted in
  `datamesh_recalculations_skipped_total`).
- Kafka auto-creation is off: a new topic is declared in `infrastructure/kafka_topology.py`, or
  producing to it fails. A topic left with another partition count stops the api and the
  orchestrator at startup (`TopologyMismatchError`); `docker compose down` clears it.
- A model with a published JSON Schema (`adapters/standards/json_schema.py`) changes its schema with
  any edit, a nested model's docstring included, and so does the first paragraph of a stated rule's
  docstring. Declare the new version there (`docs/SPEC.md` says MAJOR, MINOR or PATCH), then run
  `scripts/export_schemas.py`. A new validator on such a model is classified in
  `adapters/standards/schema_rules.py`, and a stated rule's code is pinned there by a digest
  (ADR 0013): a test fails on either until it is recorded. Never edit a file under
  `docs/schemas/`: published versions are immutable, and the `schemas` job fails.
- An `edp:` term added, removed or redefined in `adapters/standards/namespaces.py` changes
  `docs/vocab.ttl`, which the project's namespace resolves to (ADR 0006): run
  `scripts/export_vocabulary.py`, or `tests/unit/test_vocabulary.py` fails.
- Postgres schema changes may require `docker compose down -v` (destroys data).
  So does editing `docker/postgres/*.sql` — init scripts only run on a fresh volume.
- Read endpoints moved to the catalog container (port **8001**). Port 8000 now
  serves ingestion only.
- JSON-LD must go in the **default** graph. Putting `@id` next to `@graph` creates
  a named graph, and plain-`Graph` parsers then read zero triples from it.
- Marquez 0.51 ignores `POSTGRES_USER`/`POSTGRES_PASSWORD` (its bundled
  `marquez.dev.yml` hardcodes `marquez/marquez`) and needs `SEARCH_ENABLED=false`;
  `marquez-web` refuses to boot without `WEB_PORT`.
- The only required CI check is `ok`. A new CI job must be added to `ok.needs` in
  `.github/workflows/ci.yml`; never change the ruleset for it.
- PR titles must be Conventional Commits (the `pr-title` job). Dependabot's are `deps: …`, a type
  only it may use and the release notes hide (ADR 0008); a dependency pass is `build(deps):`.
- The `plan` job fails on a PR until its last commit writes the post-merge PLAN.md state.
  That includes Dependabot PRs: push that commit to the Dependabot branch, then merge.
- Release PRs (branch `release-please--…`) are the maintainer's to merge, and never pushed to:
  release-please rewrites that branch. Their CI waits for the maintainer's "Approve and run
  workflows", which the agent must not give. The `plan` job checks them like `main`, and a release
  merge never becomes `Last merged PR` (ADR 0002, decision 8).
- Mutation checks: restoring a file within the same second, at the same size, can leave a
  stale `.pyc` that Python still trusts. Clear `__pycache__` afterwards.
- Ruff skips its `EXE` rules on WSL, but CI runs on Linux: a script with a shebang
  must be committed executable (`git update-index --chmod=+x <file>`).
- The image installs exactly `uv.lock` (`uv sync --frozen`): a dependency change without a
  re-locked, committed `uv.lock` fails the Docker build. Bumping Python means changing
  `.python-version` and the Dockerfile's `FROM` together.
- An event that always fails blocks its partition, retried every
  `ORCHESTRATOR_RETRY_PAUSE_SECONDS` (watch `datamesh_events_failed_total`) until the
  M5 dead-letter topic (#49). Redelivery can still mint a duplicate version (#49).

## Notes

- `docs/ARCHITECTURE.md` has the planes, layers and write path; `docs/README.md` routes to every
  other document by the question it answers. Read ARCHITECTURE before large changes. A fact lives in
  one document; others link to it (this file is the one deliberate restatement).
- Do not add features beyond what's asked; this backs a dissertation with a
  defined scope.
