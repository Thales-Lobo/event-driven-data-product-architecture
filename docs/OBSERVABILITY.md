# Observability

**Question:** how do I watch the platform work: how fast its control plane reacts, what flowed into
what, and what the governed numbers say? **Reader:** an evaluator or operator with the full stack
running (`docker compose up --build -d`; ports and resets are in [`DEPLOYMENT.md`](DEPLOYMENT.md)).
It feeds the evaluation (Ch. 5): the event-to-product latency the qualification asks to measure
(§4.10.1) is collected here, and M4's observability ADR (#39) extends this document.

## Three tools, three questions

| Tool | Question it answers | URL |
|---|---|---|
| Grafana, over Prometheus | How fast and how healthy is the control plane? | <http://localhost:3002> |
| Marquez | What flowed into what, in which run? | <http://localhost:3000> |
| Metabase | What do the governed numbers say? | <http://localhost:3001> |

They are not interchangeable. Metrics do not show lineage, the lineage graph has no timings, and
the BI tool sees only what governance lets it see.

## How fast and how healthy: Grafana and Prometheus

Prometheus scrapes all three planes every five seconds: `api:8000/metrics`, `catalog:8001/metrics`
and the orchestrator's metrics-only port, `orchestrator:9100/metrics`. Grafana opens without a
login on a provisioned dashboard, **Data Mesh -- Event-Driven Control Plane**:

| Panel | Shows | Metric |
|---|---|---|
| Control-plane end-to-end latency | p95 and p50 per product | `datamesh_control_plane_latency_seconds` |
| Kafka consume lag | p95 per topic, from an event's production to its consumption | `datamesh_event_consume_lag_seconds` |
| Ingestion rate, Recalculation rate | Versions written per minute | `datamesh_ingestions_total`, `datamesh_recalculations_total` |
| Recalculations skipped | Products not computed because an input had no reading for the period | `datamesh_recalculations_skipped_total` |
| Events published / failed | Per topic; a failure is retried in place, never skipped | `datamesh_events_published_total`, `datamesh_events_failed_total` |
| Lineage emission outcome | OpenLineage posts by result; a failure never stops the data path | `datamesh_lineage_emissions_total` |
| Revisions per period | The version last written for each asset and reference period; above 1, the period was corrected | `datamesh_asset_version` |

**What the latency measures today.** The interval runs from the moment ingestion *starts* writing a
Base Data version to the moment the orchestrator *starts* recomputing the product. It covers the
ingestion's commit and publish, the broker and the consumer. It does not cover the recalculation's
own compute and commit, which `datamesh_recalculation_duration_seconds` measures separately. The
help text says "until the product is persisted", which overstates it; #114 fixes the definition
before the evaluation (#52) measures it. Under load, its value is M6's to establish, as a
characterization of this system and not a comparison with another
([`evaluation/`](evaluation/README.md)). A single run on a laptop proves nothing about it.

The same interval is available as data, per product version, without Prometheus:

```bash
docker compose exec postgres psql -U datamesh -d datamesh -c \
  "SELECT product_id, reference_period, product_version, triggered_by, reaction_seconds
   FROM v_control_plane_timeline ORDER BY reference_period, product_version;"
```

## What flowed into what: Marquez

Ingestion and recalculation each post an OpenLineage `RunEvent`, `START` then `COMPLETE`, after the
data is committed and the event published. In the `datamesh` namespace, the graph reads:

```text
ingest.base_industrial_production -> base_data.base_industrial_production -+
                                                                            +-> recalculate.monthly_gdp -> data_product.monthly_gdp
ingest.base_services_revenue      -> base_data.base_services_revenue      -+
```

Emission is fail-open: with Marquez stopped, ingestion and recalculation carry on, and the failure
is counted in `datamesh_lineage_emissions_total`. The CI end-to-end job runs without Marquez for
that reason. What these events contain, and how they share run identity with PROV-O, is
[`METADATA_STANDARDS.md`](METADATA_STANDARDS.md#operational-lineage-openlineage).

## What the governed numbers say: Metabase

Metabase connects as `bi_reader`, a role that can read the consumption views and nothing else. A
`sensitivity_level` is enforced, not just described: restricted assets have no row in the asset
views, a restricted input appears in the lineage only with its value withheld, and the raw tables
are out of reach (why: [`ARCHITECTURE.md`](ARCHITECTURE.md#data-and-metadata), D-012, D-024).

```bash
# The raw versioned table is unreachable for bi_reader:
docker compose exec -e PGPASSWORD=bi_reader postgres \
  psql -U bi_reader -d datamesh -c 'SELECT * FROM data_product LIMIT 1;'
# ERROR:  permission denied for table data_product

# The governed views work. Services revenue is restricted, so it is not in them at all:
docker compose exec -e PGPASSWORD=bi_reader postgres \
  psql -U bi_reader -d datamesh -c 'SELECT DISTINCT base_data_id FROM v_base_data_internal;'

# In the lineage, services revenue keeps its place as GDP's input, without its value:
docker compose exec -e PGPASSWORD=bi_reader postgres \
  psql -U bi_reader -d datamesh -c 'SELECT DISTINCT base_data_id, base_data_value, base_data_sensitivity_level FROM v_lineage_edges;'
```

| View | Holds |
|---|---|
| `v_base_data_public`, `v_data_product_public` | Public assets only |
| `v_base_data_internal`, `v_data_product_internal` | Public and internal assets, never restricted ones |
| `v_lineage_edges` | The composition lineage flattened into one row per input of each product version, each joined to the input's value in its own period. A restricted input's value is withheld, and `base_data_sensitivity_level` says why |
| `v_control_plane_timeline` | Each visible product version with its trigger and `reaction_seconds` |

`v_lineage_edges` is the evidence that the JSONB metadata is a queryable catalog, not an opaque blob.

On first use, Metabase's setup wizard asks for a database. Use host `postgres`, port `5432`,
database `datamesh`, user `bi_reader`, password `bi_reader`.

## Watching it run

### In VS Code: one key

`Ctrl+Shift+B` (`Cmd+Shift+B` on macOS) runs the default build task in `.vscode/tasks.json`. It
starts the full stack, returns once Docker reports the planes healthy, closes its own terminal,
and opens seven terminals, grouped side by side:

| Group | Terminals |
|---|---|
| Application logs | `📡 API Logs`, `🔁 Orchestrator Logs`, `📚 Catalog Logs`: one per plane |
| Kafka | `📨 Kafka - base_data.updated`, `📨 Kafka - data_product.recalculated`: each event with its key and time, as indented JSON |
| Postgres | `🐘 Postgres - base_data`, `🐘 Postgres - data_product`: the tables, refreshed by each control-plane event |

Re-running the task reuses the same terminals. More tasks are under **Tasks: Run Task**: the demo,
the standards validation, a health check, a no-cache rebuild, stop, and stop with the volumes wiped.

### By hand: the same views

```bash
docker compose logs -f orchestrator                       # or api, catalog
bash scripts/watch_kafka_topic.sh base_data.updated       # or data_product.recalculated
bash scripts/watch_table.sh "SELECT * FROM data_product ORDER BY created_at DESC;"
bash scripts/watch_table.sh "SELECT * FROM v_lineage_edges ORDER BY product_reference_period, product_version;"
```

The Kafka watcher reads its topic from the beginning. The table watcher re-runs its query each time
an event arrives on either topic, and not otherwise.
