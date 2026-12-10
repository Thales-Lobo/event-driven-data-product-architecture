# Deployment

**Question:** how do I run, configure and reset the stack, and fix it when it misbehaves?
**Reader:** an operator or evaluator on a single machine with Docker. Watching the running stack
is [`OBSERVABILITY.md`](OBSERVABILITY.md); the tests are in [`TESTING.md`](TESTING.md).

## Prerequisites

- **Docker** with **Compose v2** (`docker compose version`).
- **[uv](https://docs.astral.sh/uv/)**, for the host-side scripts (the demo, the standards
  validation, the watchers). It installs the Python in `.python-version` and the dependencies
  pinned in `uv.lock`; nothing else is installed on the host.
- Optional: **VS Code** with the extensions recommended in `.vscode/extensions.json`, for the
  one-key workflow in [`OBSERVABILITY.md`](OBSERVABILITY.md#in-vs-code-one-key).
- The ports in [Ports](#ports) free on `localhost`.

## The stack

Ten containers. The three application containers run the same image, one per plane; what each
plane may and may not do is in [`ARCHITECTURE.md`](ARCHITECTURE.md#three-planes-one-image).

| Container | Role |
|---|---|
| `api` | The ingestion plane |
| `orchestrator` | The control plane |
| `catalog` | The publication plane |
| `postgres` | The platform's database, plus the Marquez and Metabase databases |
| `kafka` | The event bus (KRaft, single node, three partitions) |
| `marquez`, `marquez-web` | OpenLineage backend and lineage graph |
| `metabase` | BI over the governed consumption views |
| `prometheus`, `grafana` | Metrics and the control-plane dashboard |

## Start, rebuild, stop, reset

```bash
docker compose up --build --detach --wait                      # everything, returns when healthy
docker compose up --build --detach --wait api orchestrator catalog   # the three planes only
```

### Rebuild after a change

`src/` and `data/` are copied into the image at build time, not mounted. After **any** change
under `src/` (including `src/datamesh/logging_config.json`) or to `docker-compose.yml`, rebuild all
three application containers. Compose silently reuses a stale image for any one you leave out, and
keeps running the old code:

```bash
docker compose down && docker compose build --no-cache api orchestrator catalog && docker compose up -d
```

A change under `data/` is read only by the ingestion plane's connectors, so rebuilding `api` is
enough (`docker compose build api && docker compose up -d api`). In VS Code, close the task
terminals first (they may be attached to containers that no longer
exist), and press `Ctrl+Shift+B` afterwards to open them again.

### Stop and reset

`docker compose down` stops the stack and keeps the data. `docker compose down -v` also deletes
the volumes, and with them **all persisted data**. It is needed after a Postgres schema change
and after editing `docker/postgres/*.sql`, because the init scripts only run on a fresh volume.

## Ports

| Service | URL | What it is |
|---|---|---|
| Ingestion API | <http://localhost:8000/docs> | Write path (connectors, ingest) |
| Catalog API | <http://localhost:8001/docs> | Read path + standards publication |
| Marquez | <http://localhost:3000> | OpenLineage lineage graph |
| Metabase | <http://localhost:3001> | BI over the governed views |
| Grafana | <http://localhost:3002> | Control-plane dashboard (anonymous access on) |
| Prometheus | <http://localhost:9090> | Raw metrics |
| Marquez API | <http://localhost:5000> | OpenLineage ingestion endpoint |
| Orchestrator metrics | <http://localhost:9100/metrics> | Control-plane metrics only — not an app API |
| Kafka | `localhost:29092` | The broker, for a client outside Compose (the demo); containers use `kafka:9092` |

## Environment variables

Only relevant when running scripts **outside** Docker Compose (containers get
these from the `environment:` block in `docker-compose.yml` instead). Copy
`.env.example` to `.env` to override defaults.

| Variable | Default | Description |
|---|---|---|
| `POSTGRES_HOST` | `postgres` (`.env.example`: `localhost`) | Postgres hostname |
| `POSTGRES_PORT` | `5432` | Postgres port |
| `POSTGRES_USER` | `datamesh` | Postgres user |
| `POSTGRES_PASSWORD` | `datamesh` | Postgres password |
| `POSTGRES_DB` | `datamesh` | Postgres database name |
| `KAFKA_BOOTSTRAP_SERVERS` | `kafka:9092` (`.env.example`: `localhost:29092`) | Kafka broker address |
| `CATALOG_BASE_URI` | `http://localhost:8001` | Base URI every published `@id` is minted under. Change it and every DCAT/PROV identifier follows. |
| `OPENLINEAGE_URL` | `http://marquez:5000` | OpenLineage backend |
| `OPENLINEAGE_ENABLED` | `true` | Set `false` to disable lineage emission entirely |
| `BI_READER_PASSWORD` | `bi_reader` | Password for the least-privilege BI role |
| `METRICS_ENABLED` | `true` | Toggle Prometheus instrumentation |
| `ORCHESTRATOR_RETRY_PAUSE_SECONDS` | `1.0` | Pause before a failed event is retried in place (at-least-once) |

## Troubleshooting

**`500 Internal Server Error` on `/ingest/csv_industrial` — "CSV source is empty"**
The `data/*.csv` or `data/*.txt` file is missing or empty inside the built image. Confirm it is
not empty on the host (`cat data/industrial_production.csv`), then
[rebuild](#rebuild-after-a-change).

**`monthly_gdp` never appears / stays 404**
It needs *both* dependencies ingested at least once **for the same reference period**. Check
`GET /base-data/base_industrial_production/versions` and
`GET /base-data/base_services_revenue/versions` — if either 404s, or has no reading for the
period you expect, ingest it first. A period with only one input gets no GDP (ADR 0003).

**`column ... reference_period does not exist`, or `duplicate key ... "uq_data_product_version"`**
The first stops the `catalog` at startup and fails the orchestrator on every event; the second
fails the orchestrator on the first product of a new period. The data volume predates per-period
keys (#37, ADR 0003), and tables are created once, never altered. The prototype migrates by reset,
which deletes the data:

```bash
docker compose down -v && docker compose up --build -d
```

**`datamesh_events_failed_total` keeps rising, with a validation error in the orchestrator's log**
The topic still holds events in a format from before #24: without the CloudEvents envelope, or with
a `value` the current contract rejects. Events from before #155 have a `type` under the retired
`org.w3id.edp` prefix, which the orchestrator also rejects. A failed event is retried in place, so it
blocks its partition. The same reset clears the topics.

**The api or the orchestrator exits at startup with `TopologyMismatchError`**
A Kafka topic exists, but not as `src/datamesh/infrastructure/kafka_topology.py` declares it, for
example with another partition count. It is never altered in place, because that would move keys
between partitions. The broker keeps no volume, so `docker compose down` and starting again
recreates the topics as declared.

**Orchestrator logs show connection errors right after startup**
Kafka's healthcheck can pass a few seconds before it reliably accepts
producer/consumer connections. The `api` and `catalog` healthchecks pass only once
`/health` answers, which for the `api` needs its Kafka producer connected, and
`docker compose up --wait` (what `scripts/start_stack.sh` runs) returns only then,
before the observability terminals open. If it still happens, just retry the
ingestion — messages aren't lost, only delayed.

**A change has no effect: old behaviour, old log format, old task layout**
The running image predates the change: [rebuild](#rebuild-after-a-change).

**`/data-products/...` returns 404 on port 8000**
Port 8000 is the ingestion plane, which serves no reads. Reads are on the catalog, port 8001
([`API.md`](API.md)).

**A `/prov` document parses but yields 0 triples**
JSON-LD statements must live in the *default* graph. Putting `@id` next to
`@graph` creates a named graph, which plain-`Graph` parsers skip entirely.
`scripts/validate_standards.py` catches this regression.

**Marquez container exits immediately**
Its bundled `marquez.dev.yml` hardcodes the `marquez/marquez` credentials and
ignores `POSTGRES_USER`/`POSTGRES_PASSWORD`, so the role must exist with that
exact name (created by `docker/postgres/01-init-databases.sql`). It also needs
`SEARCH_ENABLED=false`, or it aborts trying to reach OpenSearch. `marquez-web`
separately refuses to boot without `WEB_PORT`. Note the init SQL only runs on a
**fresh** volume — after editing it, `docker compose down -v`.

**Containers keep restarting**

```bash
docker compose ps
docker compose logs postgres
docker compose logs kafka
```

Most often a stale `pgdata` volume from an earlier schema. Reset with
`docker compose down -v` (⚠️ deletes all persisted data) and start again.
