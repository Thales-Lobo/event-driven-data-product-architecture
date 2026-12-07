# Deployment

How to run the platform locally with Docker Compose, configure it, watch it and reset it. The quick
start stays in the [README](../README.md#-getting-started); tests are in [TESTING.md](TESTING.md).

## The stack

Ten containers. The three application containers run the same image, one per plane, and never share
a process ([ARCHITECTURE.md](ARCHITECTURE.md)):

| Container | Role |
|---|---|
| `api` | Ingestion plane: writes Base Data, produces events, never consumes |
| `orchestrator` | Control plane: consumes events, recomputes Data Products, serves no HTTP API |
| `catalog` | Publication plane: read-only, no Kafka dependency at all |
| `postgres` | The single database, plus the Marquez and Metabase databases |
| `kafka` | The event bus (KRaft, single node, three partitions) |
| `marquez`, `marquez-web` | OpenLineage backend and lineage graph |
| `metabase` | BI over the governed consumption views |
| `prometheus`, `grafana` | Metrics and the control-plane dashboard |

## Start, rebuild, stop, reset

```bash
docker compose up --build -d                                   # everything
docker compose up --build --detach --wait api orchestrator catalog   # the three planes only
```

`src/` is copied into the image at build time, not mounted. After **any** change under `src/`
(including `logging_config.json`) or to `docker-compose.yml`, rebuild all three application
containers; compose silently reuses a stale image for any one you leave out:

```bash
docker compose down && docker compose build --no-cache api orchestrator catalog && docker compose up -d
```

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
| `KAFKA_BOOTSTRAP_SERVERS` | `kafka:9092` (`.env.example`: `localhost:9092`) | Kafka broker address |
| `CATALOG_BASE_URI` | `http://localhost:8001` | Base URI every published `@id` is minted under. Change it and every DCAT/PROV identifier follows. |
| `OPENLINEAGE_URL` | `http://marquez:5000` | OpenLineage backend |
| `OPENLINEAGE_ENABLED` | `true` | Set `false` to disable lineage emission entirely |
| `BI_READER_PASSWORD` | `bi_reader` | Password for the least-privilege BI role |
| `METRICS_ENABLED` | `true` | Toggle Prometheus instrumentation |
| `ORCHESTRATOR_RETRY_PAUSE_SECONDS` | `1.0` | Pause before a failed event is retried in place (at-least-once) |

## Watching it run without VS Code

Everything the VS Code tasks automate can be run by hand, in separate terminals:

```bash
# Application logs, one per plane
docker compose logs -f api            # ingestion
docker compose logs -f orchestrator   # control
docker compose logs -f catalog        # publication

# Readable Kafka event traffic (key, timestamp, indented JSON)
bash scripts/watch_kafka_topic.sh base_data.updated
bash scripts/watch_kafka_topic.sh data_product.recalculated

# Live Postgres tables, boxed and refreshed every 15s
bash scripts/watch_table.sh "SELECT * FROM base_data ORDER BY created_at DESC;"
bash scripts/watch_table.sh "SELECT * FROM data_product ORDER BY created_at DESC;"

# The composition lineage, flattened out of JSONB into a relational edge list
bash scripts/watch_table.sh "SELECT * FROM v_lineage_edges ORDER BY product_version;"
```

## Troubleshooting

**`500 Internal Server Error` on `/ingest/csv_industrial` — "CSV source is empty"**
The `data/*.csv` / `data/*.txt` mock files are missing or empty inside the
built image. Confirm their content on the host, then force a clean rebuild
(the image caches the `COPY data ./data` layer):

```bash
cat data/industrial_production.csv    # should NOT be empty
docker compose build --no-cache api orchestrator catalog
docker compose up -d
```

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

**Orchestrator logs show connection errors right after startup**
Kafka's healthcheck can pass a few seconds before it reliably accepts
producer/consumer connections. `scripts/wait_for_stack.sh` mitigates this by
polling `/health` (which itself depends on the Kafka producer connecting)
before the observability terminals open. If it still happens, just retry the
ingestion — messages aren't lost, only delayed.

**Terminals still show the old log format / old task layout after an edit**
Any change to `src/datamesh/**` (including `logging_config.json` or
`orchestrator/main.py`) or to `docker-compose.yml` only takes effect after a
rebuild — the running containers are still executing the old code. Close all
open VS Code task terminals first (old ones may still be attached to
containers that no longer exist), then:

```bash
docker compose down
docker compose build --no-cache api orchestrator catalog
docker compose up -d
```

Press `Ctrl+Shift+B` again afterwards to relaunch the terminals fresh.

**Changes to `src/` have no effect / stale behaviour**
Compose reuses an existing image instead of rebuilding it, so forgetting even
one of the three application containers silently leaves old code running:

```bash
docker compose build --no-cache api orchestrator catalog && docker compose up -d
```

**`/data-products/...` returns 404 on port 8000**
Read endpoints moved to the catalog container. Use `http://localhost:8001`.
Port 8000 now serves ingestion only.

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
