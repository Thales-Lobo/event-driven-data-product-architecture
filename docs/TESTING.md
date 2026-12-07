# Testing

**Question:** how do we know the code does what the dissertation claims? **Reader:** a reviewer or
committee member weighing that evidence, and a developer adding a test. It is source material for
the evaluation's argument that the tests are adequate.

Three layers, each in its own directory, each answering a different question. A test proves a
claim of the dissertation only if it fails when that claim is broken, so every test here is
checked against a deliberate mutation before it is merged.

## The three layers

| Layer | Directory | What it exercises | Needs | Run it |
|---|---|---|---|---|
| Unit | `tests/unit/` | Domain models, events, rules, identity, the standards projections, connectors, the PLAN.md checker; no I/O | nothing | `uv run pytest -m unit` |
| Integration | `tests/integration/` | The write path, the consumer, the catalog's reads and the governance views against real Postgres 16 and Kafka 3.9 | Docker | `uv run pytest -m integration` |
| End-to-end | `tests/e2e/` | The running Compose stack, over HTTP only, through all three planes | the stack up | `uv run pytest -m e2e` |

- **Unit** tests import the code directly and never touch the network, a database or a broker.
- **Integration** tests start Postgres and Kafka once per session with
  [testcontainers](https://testcontainers.com/), using the images from `docker-compose.yml`
  (`tests/integration/conftest.py`). Each test gets truncated tables and its own topics, so tests
  never see each other's rows or events.
- **End-to-end** tests import nothing from the platform. They write only through the ingestion
  plane (:8000) and read only the catalog (:8001) and the orchestrator's metrics (:9100), so
  whatever they observe can only have crossed the control plane through Kafka. Start the stack
  first:

  ```bash
  docker compose up --build --detach --wait api orchestrator catalog
  uv run pytest -m e2e
  docker compose down --volumes   # when done; this deletes the data
  ```

  | Variable | Default | Meaning |
  |---|---|---|
  | `E2E_INGESTION_URL` | `http://localhost:8000` | Ingestion plane |
  | `E2E_CATALOG_URL` | `http://localhost:8001` | Publication plane |
  | `E2E_METRICS_URL` | `http://localhost:9100` | Control plane's metrics, where a skipped recalculation shows |
  | `E2E_STARTUP_TIMEOUT` | `120` | Seconds to wait for `/health` (`/metrics` for the orchestrator) |
  | `E2E_PROPAGATION_TIMEOUT` | `60` | Seconds to wait for a product to reflect an event |

## Conventions

- **The directory is the marker.** `tests/conftest.py` gives every test the marker of its
  directory, and a test outside `tests/<layer>/` is a usage error, so a test cannot forget its
  marker and `-m` always selects whole layers.
- **Strict by default** (`[tool.pytest.ini_options]` in `pyproject.toml`): warnings are errors,
  unknown markers and config keys are errors, imports use `importlib` mode, and async tests run
  under pytest-asyncio's `auto` mode. Tests are type-checked with `mypy --strict` like the code.
- **Assert what the platform converges to.** The control plane is asynchronous, so an end-to-end
  assertion polls for a state within a bound (`eventually` in `tests/e2e/conftest.py`), never after
  a fixed sleep, and does not depend on the order in which differently keyed events are consumed.
- **Prove an absence once the event is handled, not after a sleep.** A skipped recalculation
  leaves nothing in the catalog, so the test waits for the orchestrator to report the event handled
  (`datamesh_recalculation_duration_seconds_count` for that Base Data: one observation per event,
  recomputed or skipped, after its commit) and then asserts that nothing appeared. One Base Data's
  events share a key, hence a partition, and are handled in order (step 2 of
  `tests/e2e/test_gdp_propagation.py`, which also asserts the skip is counted).
- **Assert relative to what the platform returned.** End-to-end tests compare lineage with the
  versions their own ingestions returned, never with absolute version numbers, so they also hold on
  a stack that already has history.
- **Do not encode semantics already decided to change.** When an ADR has decided a change that is
  not implemented yet, choose a scenario whose outcome is the same before and after it, and put the
  case that differs, inverted, in the issue that makes the change. The GDP end-to-end test
  (#16) holds under both latest-wins and per-period products (ADR 0003) for this reason.

## Mutation checks

Every behavioural test is shown to fail on the code it guards before it is merged, and the PR body
records how: run against the previous version of the code, or with the guarded line changed (an
ordering reversed, a version off by one, a service stopped). A test that still passes with its
assertion removed, or against the broken code, is not a test of that behaviour.

Restoring a file within the same second and at the same size can leave a stale `.pyc` that Python
still trusts, so clear `__pycache__` after a mutation check.

## Coverage

Coverage is gated **per architectural layer**, not as one total (#102). A single number cannot see
one layer regress while another improves: a drop in `domain/`, which carries the invariants, would
hide behind integration tests raising `infrastructure/`. Each layer in
[`ARCHITECTURE.md`](ARCHITECTURE.md#layers) has its own gate in `pyproject.toml`
(`[tool.datamesh.coverage]`), and `scripts/coverage_by_layer.py` fails when any layer is below it:

```bash
uv run pytest -m "unit or integration" --cov --cov-report=json:coverage.json
uv run pytest -m unit --cov --cov-report=json:coverage-unit.json
uv run python scripts/coverage_by_layer.py --all coverage.json --unit coverage-unit.json
```

| Layer | Measured by | Gate | Why this measure |
|---|---|---:|---|
| `domain` | unit only | 100% | No I/O: its claims must be proven by tests that cannot pass by accident through a database |
| `adapters/standards` | unit only | 92% | No I/O, as `domain` |
| `adapters/sources` | unit + integration | 85% | |
| `application` | unit + integration | 81% | The use cases are exercised against real Postgres and Kafka |
| `infrastructure` | unit + integration | 77% | |
| `config` | unit + integration | 100% | |
| `api`, `orchestrator`, `catalog` | unit + integration | 22%, 0%, 0% | The entrypoints run inside containers, so only the end-to-end tests reach them, and those are not measured. The gates record this gap rather than hide it in a total |

- **A ratchet per layer.** Each gate is the layer's measured coverage, rounded down. The PR that
  improves a layer raises its gate, and the report says when one can be raised ("raise the gate to
  N"). Lowering a gate needs a reason recorded in the PR.
- **Every module is in exactly one layer.** The script fails on a file with code that no layer, or
  two, claims, and a unit test checks the map against the package. So the total cannot fall further
  than the layers do: it is reported (64.12% as of #102), not gated.
- **Coverage is branch coverage** (`branch = true`), computed as coverage.py does: covered lines
  and branches over all lines and branches. Its input is the `coverage json` of each run.

Coverage measures what the tests *execute*, not what they *check*. Deleting
`tests/unit/test_metadata.py`, 52 tests of the domain's validation, leaves `domain` at 100%:
other unit tests execute the same lines. Whether the tests would notice a wrong line is what
mutation testing measures (#103).

## In CI

| Job | Runs |
|---|---|
| `test (unit + integration, py3.14)` and `(py3.12)` | Both layers, then the unit layer alone, then the coverage gate per layer (its table is in the job summary), on the pinned and the minimum supported Python |
| `e2e (compose stack)` | Builds the image, starts the three planes with Postgres and Kafka, runs `-m e2e`, prints the service logs on failure, always tears down with volumes. Marquez is left out, which also shows that lineage emission is fail-open |
| `lint` | `ruff format --check`, `ruff check`, `mypy src scripts tests` |
| `docs` | markdownlint over every Markdown file, then lychee (`lychee.toml`) over every link in them: relative file links, their anchors (`file.md#section`, within and across files), and external URLs (2xx or 429 accepted, three retries). Excluded, each for a reason given in `lychee.toml`: `localhost` (the stack is not running in the job), URL templates such as `{version}`, repository pages that need a login or do not exist before a release, and the generated `CHANGELOG.md`. The link check also runs daily, so link rot is reported when no PR is open |

All of them are required through the single `ok` check (ADR 0002).
