# Dependencies

**Question:** why is each dependency here, and how is it kept pinned, safe and current?
**Reader:** a developer adding or bumping one, and a reviewer auditing the supply chain.

Every dependency is here with the reason it exists. Adding one means adding a row, and justifying
it in the PR body (`CLAUDE.md`).

## Policy

- **uv only.** Dependencies are declared in `pyproject.toml` and pinned in `uv.lock`, which is
  committed. CI and the image install exactly the lock (`uv sync --frozen`), so a dependency change
  without a re-locked `uv.lock` fails the build. Never `pip install`.
- **Python** 3.14 is pinned (`.python-version`, the image); the package supports 3.12+, and CI
  tests both.
- **Advisories are checked before adding or bumping**, against the GitHub advisory database:

  ```bash
  gh api "/advisories?ecosystem=pip&affects=<PyPI-name>@<version>" -q length   # 0 = none known
  ```

  The name is case-sensitive as PyPI spells it (`PyYAML`, `Pygments`). New transitive packages are
  checked too; #82 is the example: holding `packaging` back would have resolved a `virtualenv`
  affected by twelve advisories.
- **Dependabot opens security updates only** (`.github/dependabot.yml`; ADR 0002, decision 4). Version
  updates happen in one deliberate **dependency pass at the end of each milestone** (#83 for M1).
  Dependabot's PRs are titled `deps: …`, a type only it may use, which the release notes hide; a
  dependency pass is `build(deps): …` and shows (ADR 0008, decision 2).
- **Everything outside uv is pinned too.** Actions are pinned to commit SHAs and pre-commit hooks
  to frozen commit SHAs. The `Dockerfile` pins its base image and the uv binary by digest, and CI
  pins the gitleaks image by digest. Compose images are pinned by tag.
  Resolve a tag to its commit with `git ls-remote --tags <repo> '<tag>*'` (the `^{}` line for an
  annotated tag). Do not trust `pre-commit autoupdate --freeze` blindly: in the M1 pass it
  proposed gitleaks v8.30.0 over the pinned v8.30.1, and a tag object instead of a commit.

## Runtime

Installed in the image (`uv sync --frozen --no-dev`) and used by the three processes.

| Package | Why |
|---|---|
| `fastapi` | The two HTTP planes: ingestion (`api`) and publication (`catalog`) |
| `uvicorn[standard]` | ASGI server for both HTTP planes |
| `pydantic` | The canonical metadata model; `extra="forbid"` validation is the computational-governance claim |
| `pydantic-settings` | Configuration from the environment (`datamesh.config`) |
| `sqlmodel` | Table models shared by the write and read paths |
| `sqlalchemy[asyncio]` | Async engine, JSONB containment queries, the consumption views |
| `asyncpg` | Async PostgreSQL driver |
| `aiokafka` | The event bus: keyed producer on the ingestion plane, consumer with manual offset commits on the control plane |
| `httpx` | The OpenLineage client (fail-open, with a timeout) |
| `prometheus-client` | The `/metrics` endpoints and the control-plane latency histograms |

## Development

Installed by `uv sync`, never in the image.

| Package | Why |
|---|---|
| `ruff` | Formatting and linting (CI `lint` job and the pre-commit hook, both from `uv.lock`) |
| `mypy` | Strict type checking of `src`, `scripts` and `tests` |
| `rdflib` | `scripts/validate_standards.py` and the unit tests' vocabulary check (#123): the published JSON-LD documents parse as RDF, in the standards' vocabularies |
| `pyld` | A second JSON-LD processor for the annotated records (#198). It follows the JSON-LD 1.1 algorithms, and rdflib accepted a context that they read differently: the business domain came out as text. It brings `lxml`, `cachetools` and `frozendict`; none has a known advisory (OSV, 2026-12-16) |
| `pytest` | Test runner for the three layers (`docs/TESTING.md`) |
| `pytest-asyncio` | Async tests (the write path, the consumer loop) |
| `pytest-cov` | Coverage of the unit and integration runs, written as `coverage json` for the per-layer gate |
| `testcontainers` | Real Postgres and Kafka for the integration layer |
| `pre-commit` | Runs the hooks in `.pre-commit-config.yaml`, locally and in CI |
| `jsonschema` | The unit tests validate every OpenLineage event and facet against the spec's JSON Schemas (2020-12), resolved offline from pinned copies through `referencing` (#124), and every control-plane message against the CloudEvents JSON Schema (draft-07, #24). `scripts/export_schemas.py` checks the platform's own schemas against the 2020-12 metaschema in CI (#25). The reference implementation of JSON Schema for Python; with `referencing`, `jsonschema-specifications`, `rpds-py` and `attrs`, none with a known advisory |
| `types-jsonschema` | Its type stubs (typeshed), so `mypy --strict` checks the tests that use it |
| `mutmut` | Mutation score of the unit suite over the layers without I/O (the `Mutation` workflow, `docs/TESTING.md`). Chosen over Cosmic Ray, whose 8.9.0 declares Python up to 3.13 and runs each mutant in a fresh process; mutmut 3.10.0 declares 3.14, runs the 1934 mutants in about 25 s, and filters the mutants `mypy` rejects. It brings `libcst`, `setproctitle` and `textual` (its terminal browser) with their dependencies; none has a known advisory |

`httpx` also drives the host-side demo, `scripts/trigger_demo.py`, and the end-to-end tests.

## Tools outside the Python environment

| Tool | Where | Why |
|---|---|---|
| uv 0.13.13 | `Dockerfile`, by digest | Installs `uv.lock` into the image |
| gitleaks 8.30.1 | pre-commit hook; CI image by digest | Secrets in staged changes and in the full history |
| zizmor 1.33.1 | pre-commit hook | Security lint for GitHub Actions workflows |
| markdownlint-cli2 0.24.2 | pre-commit hook; CI action | Markdown style (`.markdownlint-cli2.yaml`) |
| lychee 0.24.2 | CI action | Links and their anchors in every Markdown file (`lychee.toml`) |
| release-please | CI action | The changelog and the release PR (ADR 0002, decision 8) |
| OpenSSF Scorecard | CI action | Supply-chain score of `main` |

## Container images

| Image | Why |
|---|---|
| `python:3.14-slim` (by digest) | Base of the single application image the three planes run |
| `postgres:16-alpine` | Base Data, Data Products, definitions, consumption views; also hosts the Marquez and Metabase databases |
| `apache/kafka:3.9.2` | The event bus, single node in KRaft mode, three partitions |
| `marquezproject/marquez:0.51.1` and `marquez-web:0.51.1` | OpenLineage backend and lineage graph UI |
| `metabase/metabase:v0.54.24` | BI over the governed consumption views, through a least-privilege role |
| `prom/prometheus:v3.16.0` | Scrapes the three planes' metrics |
| `grafana/grafana:11.6.16` | The control-plane dashboard |
