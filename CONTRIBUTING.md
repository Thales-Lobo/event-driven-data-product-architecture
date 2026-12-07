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
  the commit message.
- The `ok` CI check must pass. `main` accepts changes only through pull requests.
- Architectural decisions are recorded as [MADR](https://adr.github.io/madr/) ADRs in
  [`docs/adr/`](docs/adr/). Departures from the qualification text are logged in
  [`docs/DIVERGENCE_LOG.md`](docs/DIVERGENCE_LOG.md).
- The architecture invariants in `CLAUDE.md` are non-negotiable. They encode the dissertation's
  claims.

## Local setup

```bash
uv sync                          # Python from .python-version, dependencies pinned in uv.lock
uv run pre-commit install        # hooks on commit: hygiene, ruff, gitleaks, zizmor, markdownlint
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
├── start_stack.sh, wait_for_stack.sh                       # start, then wait for /health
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
