# Contributing

**Question:** how is the project developed, and where does everything live? **Reader:** a
developer reading or changing the code, and anyone deciding whether to open an issue or a PR.

This repository is the reference implementation of a Master's dissertation at IME-USP. It has one
maintainer, and its scope is fixed by the dissertation. The code is open source under the
[MIT License](LICENSE).

- **Issues** are welcome for bugs, questions and reproducibility problems.
- **Pull requests from outside contributors are not merged** while the dissertation is in progress:
  every change has to be traceable to the research and recorded in
  [`docs/DIVERGENCE_LOG.md`](docs/DIVERGENCE_LOG.md). Forks are welcome under the license.
- **Security reports** go through private vulnerability reporting, as described in
  [`SECURITY.md`](SECURITY.md).

## How the project is developed

The working protocol is in [`CLAUDE.md`](CLAUDE.md), and the current state and backlog are in
[`docs/PLAN.md`](docs/PLAN.md). In short:

- One GitHub issue per task, grouped into milestones M0–M6. One branch per issue, named
  `<type>/m<N>-<slug>`.
- [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/) scoped by layer
  (`feat(domain): ...`, `fix(orchestrator): ...`). PRs are squash-merged, so the PR title becomes
  the commit message. The release notes record the engineering of the artifact, so every type
  shows in them except `deps`, which only Dependabot may use (ADR 0008).
- The `ok` CI check must pass. `main` accepts changes only through pull requests, merged by
  GitHub's auto-merge once `ok` is green (see [Waiting](#waiting)).
- Architectural decisions are recorded as [MADR](https://adr.github.io/madr/) ADRs in
  [`docs/adr/`](docs/adr/). An accepted ADR's body never changes: a decision that changes, or
  whose premise stops holding, gets a new ADR that supersedes it, and only the old one's status
  block changes, to name its successor. A typo, a dead link or a disclosure is appended to the
  ADR's final `## Amendments` section, dated and naming its PR. The record then shows what was
  believed, when it stopped holding, and every edit made to it. Departures from the qualification
  text are logged in [`docs/DIVERGENCE_LOG.md`](docs/DIVERGENCE_LOG.md), append-only. The `record`
  CI job checks both, against the branch a PR merges into.
- **The record changes only forward** (ADR 0008). A merged PR's title or body, a commit message,
  an accepted ADR and a divergence row are never rewritten so that something derived from them,
  such as the release notes, reads better. A factual error is corrected by a comment, an amendment
  or a new row.
- What the dissertation will claim is a row in
  [`docs/evaluation/CLAIMS.md`](docs/evaluation/CLAIMS.md), with its evidence and what would refute it.
  A claim that turns out to say too much changes its status there, with a line that says why. The
  `record` job checks it.
- The architecture invariants in `CLAUDE.md` are non-negotiable. They encode the dissertation's
  claims.

## Waiting

The platform's claim is reactive orchestration without polling, so its own automation does not poll
either: no sleep loops in scripts, in CI, or in the commands used to work on the repository. Block
on the event that answers the question, with a bound, and only when the next step needs the answer.

| Waiting for | Block on |
|---|---|
| A PR to merge once `ok` is green | Nothing: `gh pr merge --auto --squash` hands the merge to GitHub. Go on with the next task |
| A PR's checks, when the next task needs their result | `gh pr checks <N> --watch`, or `gh run watch <run-id>` |
| A PR's state, or a review | `gh event listen --resource <PR URL> --event <type>` (a GitHub CLI preview) |
| The stack to be ready | `docker compose up --wait`, on the healthchecks in `docker-compose.yml` |
| The control plane to react | its `data_product.recalculated` event, as `scripts/trigger_demo.py` and `tests/e2e/` do |
| A table to change | the events that follow its commits, as `scripts/watch_table.sh` does |

- **A task that only needs a PR's code**, not its merge, branches from that PR's branch and merges
  `main` in once the PR lands.
- **A readiness probe is still a probe**: a process that announces nothing can only be asked. It is
  declared once, where the platform runs it (a compose healthcheck), and clients block on its
  result instead of writing their own loop.

## Local setup

```bash
uv sync                          # Python from .python-version, dependencies pinned in uv.lock
uv run pre-commit install        # hooks on commit and push: hygiene, ruff, gitleaks, zizmor, markdownlint
uv run ruff check . && uv run mypy src scripts tests
docker compose up --build -d     # full stack; ports and resets: docs/DEPLOYMENT.md
```

## Where everything lives

The dependency direction between the packages under `src/datamesh/`, and why it is enforced, is in
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md#layers).

```text
src/datamesh/
├── domain/            # metadata model, events, ingestion contract: pydantic and stdlib only
├── infrastructure/    # tables, engine, Kafka producer and consumer, OpenLineage client,
│                      #   metrics, the governed consumption views
├── application/       # use cases (ingest, recalculate, catalog reads), business-rule registry
├── adapters/
│   ├── sources/       # inbound connectors (CSV, TXT, mock API) and their registry
│   └── standards/     # outbound projections: JSON-LD context, DCAT 3, PROV-O, schema.org,
│                      #   OpenLineage
├── api/               # the ingestion plane's entrypoint
├── orchestrator/      # the control plane's entrypoint
└── catalog/           # the publication plane's entrypoint
tests/
├── unit/              # no I/O
├── integration/       # real Postgres and Kafka in testcontainers
└── e2e/               # against the running Compose stack
scripts/
├── trigger_demo.py        # the GDP case end to end, over HTTP
├── validate_standards.py  # the published documents parse as RDF
├── check_plan_sync.py     # docs/PLAN.md agrees with GitHub (the plan CI job)
├── progress.py            # the progress in the README and PLAN.md, and its bars, from GitHub's milestones
├── check_skipped_links.py # the links the link check skips, and a request to each from here
├── check_session.py      # what an unclean stop left: /resume's first step, and the pre-push hook
├── start_stack.sh                                         # start, return once healthy
└── watch_table.sh, watch_kafka_topic.sh, format_kafka_line.py  # live views of tables and topics
data/                  # the mock sources' files, copied into the image
docker/                # Postgres init (databases, least-privilege roles), Prometheus, Grafana
docs/                  # every document, indexed in docs/README.md; adr/ holds the decisions
.github/               # CI, release and Scorecard workflows; Dependabot; issue and PR templates
.vscode/tasks.json     # the one-key workflow (docs/OBSERVABILITY.md)
Dockerfile             # one image, three entrypoints
docker-compose.yml     # the ten-container stack (docs/DEPLOYMENT.md)
```

A new source format is a connector class under `adapters/sources/`, registered in its
`registry.py`; nothing else changes. A new business rule, or a new version of one, is a
registration in `application/business_rules.py` (why versions are immutable:
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md#data-and-metadata)).
