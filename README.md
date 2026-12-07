<!-- markdownlint-disable-file MD041 -->
<div align="center">

# 🌐 Event-Driven Data Product Platform

**A reference implementation of a decentralized, Data Mesh–inspired architecture
with active metadata and a reactive event-driven control plane.**

[![CI](https://github.com/Thales-Lobo/event-driven-data-product-architecture/actions/workflows/ci.yml/badge.svg)](https://github.com/Thales-Lobo/event-driven-data-product-architecture/actions/workflows/ci.yml)
[![CodeQL](https://github.com/Thales-Lobo/event-driven-data-product-architecture/actions/workflows/github-code-scanning/codeql/badge.svg)](https://github.com/Thales-Lobo/event-driven-data-product-architecture/actions/workflows/github-code-scanning/codeql)
[![OpenSSF Scorecard](https://api.securityscorecards.dev/projects/github.com/Thales-Lobo/event-driven-data-product-architecture/badge)](https://scorecard.dev/viewer/?uri=github.com/Thales-Lobo/event-driven-data-product-architecture)
[![Python](https://img.shields.io/badge/python-3.12%2B-blue?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-async%20API-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Kafka](https://img.shields.io/badge/Kafka-event%20bus-231F20?logo=apachekafka&logoColor=white)](https://kafka.apache.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![uv](https://img.shields.io/badge/deps-uv-de3423)](https://docs.astral.sh/uv/)
[![Docker](https://img.shields.io/badge/deploy-docker%20compose-2496ED?logo=docker&logoColor=white)](https://docs.docker.com/compose/)
[![License](https://img.shields.io/badge/license-see%20LICENSE-lightgrey)](./LICENSE)

</div>

---

## 📑 Table of Contents

- [🚀 Overview](#-overview)
- [🧱 Architecture](#-architecture)
- [🧩 Core Concepts](#-core-concepts)
- [📂 Project Structure](#-project-structure)
- [📋 Prerequisites](#-prerequisites)
- [⚡ Getting Started](#-getting-started)
- [🔭 One-Key Observability Workflow (VS Code)](#-one-key-observability-workflow-vs-code)
- [📈 Observability & Tooling](#-observability--tooling)
- [💻 Development](#-development)
- [🎓 Academic Context](#-academic-context)
- [📄 License](#-license)

---

## 🚀 Overview

This project implements the platform architecture proposed in the dissertation
*"Event-Driven Data Product Architecture: Active Metadata and Federated
Governance"* — a **Data Mesh**–inspired system that structurally separates
**Base Data** (high-fidelity source preservation) from **Data Products**
(governed, business-rule-driven compositions), synchronized through an
**event-driven control plane** instead of static batch pipelines.

The reference use case is a simplified monthly **GDP indicator**, computed as
a weighted average of two upstream Base Data assets (industrial production and
services revenue) ingested from three heterogeneous mock sources — a CSV file,
a TXT file, and a mock REST API — demonstrating that the platform can absorb
new source formats without touching its core logic.

Every Base Data and Data Product record is **immutable and versioned**, and
every Data Product carries a `composition_lineage`: the exact upstream
versions and timestamps it was computed from — the structural foundation for
auditability and traceability described in the dissertation.

That internal model is then **published through established standards** —
DCAT 3, Dublin Core, schema.org, W3C PROV-O and OpenLineage — without changing
a single line of `domain/`. See [`docs/METADATA_STANDARDS.md`](docs/METADATA_STANDARDS.md).

## 🧱 Architecture

```mermaid
flowchart LR
    subgraph Sources["Heterogeneous Sources"]
        CSV[("CSV file")]
        TXT[("TXT file")]
        EXT[("Mock REST API")]
    end

    subgraph API_C["api container — ingestion plane"]
        Ingest["Ingestion Service"]
    end

    subgraph KAFKA_C["kafka"]
        T1(["topic: base_data.updated"])
        T2(["topic: data_product.recalculated"])
    end

    subgraph ORCH_C["orchestrator container — control plane"]
        Recalc["Recalculation Service"]
    end

    subgraph PG_C["postgres"]
        BD[("base_data")]
        DPD[("data_product_definition")]
        DP[("data_product")]
        VW[["governed views"]]
    end

    subgraph CAT_C["catalog container — publication plane"]
        Cat["Catalog + Standards Projections"]
    end

    subgraph TOOLS["External Tooling"]
        MQ["Marquez<br/>(OpenLineage)"]
        MB["Metabase<br/>(as bi_reader)"]
        GRAF["Grafana<br/>+ Prometheus"]
    end

    CSV --> Ingest
    TXT --> Ingest
    EXT --> Ingest
    Ingest -- persists version --> BD
    Ingest -- publishes event --> T1
    T1 -- consumed by --> Recalc
    Recalc -- reads deps for the event's period --> BD
    Recalc -- reads subscriptions --> DPD
    Recalc -- persists new version --> DP
    Recalc -- publishes event --> T2
    Ingest -. OpenLineage .-> MQ
    Recalc -. OpenLineage .-> MQ
    BD --> Cat
    DP --> Cat
    DPD --> Cat
    Cat -- "DCAT / PROV / schema.org" --> Consumers(["Harvesters & Auditors"])
    VW --> MB
    Ingest -. metrics .-> GRAF
    Recalc -. metrics .-> GRAF
    Cat -. metrics .-> GRAF
```

> **Container segregation is deliberate, and the split is by *plane*, not by
> entity.** The three application containers share one Docker image and run as
> fully independent processes:
>
> | Container | Plane | Kafka | HTTP | Writes | Scales with |
> |---|---|---|---|---|---|
> | `api` | ingestion | produces only | serves :8000 | yes | source count & frequency |
> | `orchestrator` | control | consumes only | metrics port :9100 only | yes | product fan-out |
> | `catalog` | publication | **none at all** | serves :8001 | never | consumer query volume |
>
> Those are three genuinely independent scaling axes, which is what justifies
> three processes rather than one. The catalog has no Kafka dependency
> whatsoever, so a broker outage degrades *reactivity* without taking discovery
> or audit down with it; and because it never writes, a harvester crawling the
> catalog can never contend with the ingestion path.
>
> See [Troubleshooting](docs/DEPLOYMENT.md#troubleshooting) and the in-repo docstrings for the
> reasoning behind every resilience choice (`enable_auto_commit=False`,
> idempotent Kafka producer, partition keying by entity id, fail-open lineage).

## 🧩 Core Concepts

| Concept | What it means here |
|---|---|
| **Base Data** | An immutable, versioned raw/near-raw reading from a single external source (e.g. `base_industrial_production`). Analogous to a Data Lake layer. |
| **Data Product** | An immutable, versioned, curated output composed from one or more Base Data assets plus a business rule (e.g. `monthly_gdp`). |
| **Active Metadata** | Metadata that *triggers* behavior (a recalculation) rather than merely describing state after the fact. |
| **4-Dimensional Metadata** | Every asset carries **Technical**, **Operational**, **Business**, and **Governance** metadata, strictly validated with Pydantic (`extra="forbid"`). |
| **Composition Lineage** | The exact upstream `base_data_id` + `version` + `timestamp_used` a Data Product version was computed from — the audit trail. |
| **Control Plane** | The orchestrator: it reacts to `base_data.updated` events and recomputes every dependent Data Product automatically. |

## 📂 Project Structure

```text
event-driven-data-product-architecture/
├── docker-compose.yml          # 3 app containers + postgres, kafka, marquez, metabase, prometheus, grafana
├── Dockerfile                  # single image, three entrypoints
├── pyproject.toml / uv.lock    # dependency management (uv)
├── data/                       # mock heterogeneous sources (CSV, TXT)
├── docker/
│   ├── postgres/               # companion DBs + least-privilege roles (init-only)
│   ├── prometheus/             # scrape config for the three planes
│   └── grafana/                # provisioned datasource + control-plane dashboard
├── scripts/
│   ├── trigger_demo.py         # end-to-end demo driver (via HTTP)
│   ├── validate_standards.py   # published documents are valid, queryable RDF
│   ├── start_stack.sh          # build + up + wait-until-healthy
│   ├── wait_for_stack.sh       # polls /health with timeout
│   ├── watch_table.sh          # live-loop a Postgres query (boxed table)
│   ├── watch_kafka_topic.sh    # stream Kafka topic traffic
│   └── format_kafka_line.py    # pretty-prints raw Kafka console output
└── src/datamesh/
    ├── domain/                 # metadata, events, ingestion contracts (pure)
    │                           #   -- untouched by the standards work, by design
    ├── infrastructure/         # SQLModel tables, DB engine, Kafka producer,
    │                           #   OpenLineage transport, Prometheus metrics,
    │                           #   governance-enforcing consumption views
    ├── application/            # use cases: ingest, recalculate, catalog reads
    ├── adapters/
    │   ├── sources/            # inbound: CSV / TXT / API connectors + registry
    │   └── standards/          # outbound: JSON-LD context, DCAT 3, PROV-O,
    │                           #   schema.org, OpenLineage projections
    ├── api/                    # === api container ===          ingestion plane
    ├── orchestrator/           # === orchestrator container === control plane
    └── catalog/                # === catalog container ===      publication plane
```

## 📋 Prerequisites

- **Docker** + **Docker Compose v2** (`docker compose version`)
- **[uv](https://docs.astral.sh/uv/)** — used to run host-side scripts (the demo driver) with the exact pinned
  dependencies from `uv.lock`
- (Optional, for the VS Code workflow) **VS Code** with the recommended extensions from `.vscode/extensions.json`

## ⚡ Getting Started

```bash
# 1. Install host-side dependencies (used by the scripts)
uv sync

# 2. Build and start every container
docker compose up --build -d

# 3. Confirm both HTTP planes are up
curl http://localhost:8000/health   # ingestion  → {"status":"ok"}
curl http://localhost:8001/health   # catalog    → {"status":"ok"}

# 4. Run the end-to-end demo
uv run python scripts/trigger_demo.py

# 5. Verify the published standard documents really are valid RDF
uv run python scripts/validate_standards.py
```

What each step of the demo shows, and how to run it by hand: [`docs/WALKTHROUGH.md`](docs/WALKTHROUGH.md).
Every endpoint, by the question it answers: [`docs/API.md`](docs/API.md). Ports, environment
variables, resets and troubleshooting: [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md).

If you use VS Code, steps 2–3 (plus six live observability terminals) are a
single keystroke away — see the next section.

## 🔭 One-Key Observability Workflow (VS Code)

Press **`Ctrl+Shift+B`** (`Cmd+Shift+B` on macOS). This runs the default build
task defined in `.vscode/tasks.json`, which:

1. Builds and starts the full stack, blocking until `/health` responds (no
   blind `sleep`s — it genuinely waits for readiness), then **closes its own
   terminal automatically** once setup finishes.
2. Opens **seven long-running terminals**, grouped by what they let you observe:

| Group | Terminals | What you're watching |
|---|---|---|
| **1 — Application Logs** | `📡 API Logs`, `🔁 Orchestrator Logs`, `📚 Catalog Logs` | One per plane: ingestion, control, publication |
| **2 — Kafka Message Bus** | `📨 Kafka - base_data.updated`, `📨 Kafka - data_product.recalculated` | Event traffic, pretty-printed (key, timestamp, indented JSON) |
| **3 — Postgres Tables** | `🐘 Postgres - base_data`, `🐘 Postgres - data_product` | Live table state, boxed and refreshed every 15 seconds |

Terminals within the same group are placed in the same panel/column, so
related views stay next to each other instead of scattering across the
screen. Each terminal is `dedicated`, meaning re-running the build task
reuses the same terminal instead of piling up new ones.

All application logs use short `HH:MM:SS` timestamps and drop noisy details
(client IPs, redundant service tags) to stay easy to scan without losing any
information.

Additional on-demand tasks (via **`Ctrl+Shift+P` → "Tasks: Run Task"**):

- `🎬 Run Demo Script (trigger_demo.py)`
- `🏷️ Validate Metadata Standards`
- `🩺 Health Check` (probes both :8000 and :8001)
- `🔨 Rebuild (no cache)` (all three application containers)
- `🛑 Stop Stack`
- `🔥 Stop and Wipe Volumes (reset Postgres data)`

## 📈 Observability & Tooling

Three tools, three distinct questions. They are not interchangeable, and
conflating them is a common mistake:

| Tool | Question it answers | Not for |
|---|---|---|
| **Grafana + Prometheus** | *How fast and how healthy is the control plane?* | lineage |
| **Marquez** | *What flowed into what, in which run?* | metrics |
| **Metabase** | *What do the numbers say?* | either of the above |

### Grafana — quantitative evidence (<http://localhost:3002>)

A dashboard is provisioned automatically (no login needed — anonymous viewing is
enabled). The headline metric is
`datamesh_control_plane_latency_seconds`: wall-clock time from a Base Data change
occurring to the dependent Data Product version being persisted. In a batch
architecture this value is bounded below by the schedule interval; here it is
typically **single-digit milliseconds**.

The same figure is queryable as data, without Prometheus:

```sql
SELECT product_id, product_version, triggered_by, reaction_seconds
FROM v_control_plane_timeline ORDER BY product_version;
```

### Marquez — the lineage graph (<http://localhost:3000>)

The orchestrator and the ingestion service post OpenLineage `RunEvent`s after
each execution. Open the `datamesh` namespace to see
`ingest.* → base_data.* → recalculate.monthly_gdp → data_product.monthly_gdp`.

Emission is **fail-open**: if Marquez is down, ingestion and recalculation carry
on untouched and the failure is counted in `datamesh_lineage_emissions_total`.
Lineage describes the data path; it must never be able to break it.

### Metabase — consumption with governance enforced (<http://localhost:3001>)

Metabase connects as **`bi_reader`**, a least-privilege role that can read the
governance-filtered views and *nothing else*. This is the point: without it,
`sensitivity_level` would be a description of a policy nobody enforces.

```bash
# The raw versioned table is unreachable for bi_reader:
docker compose exec -e PGPASSWORD=bi_reader postgres \
  psql -U bi_reader -d datamesh -c 'SELECT * FROM data_product LIMIT 1;'
# → ERROR: permission denied for table data_product

# The governed view works, and restricted assets are absent from it entirely:
docker compose exec -e PGPASSWORD=bi_reader postgres \
  psql -U bi_reader -d datamesh -c 'SELECT * FROM v_data_product_internal;'
```

Available views: `v_base_data_public` / `_internal`,
`v_data_product_public` / `_internal`, `v_lineage_edges` (the composition
lineage flattened into a relational edge list — proof that the JSONB metadata is
a queryable catalog, not an opaque blob) and `v_control_plane_timeline`.

**First run** requires Metabase's setup wizard. Add the database with:
host `postgres`, port `5432`, database `datamesh`, user `bi_reader`,
password `bi_reader`.

## 💻 Development

| Topic | Where |
|---|---|
| Setup, hooks, branches and PRs | [`CONTRIBUTING.md`](CONTRIBUTING.md) |
| The three test layers and the coverage gate | [`docs/TESTING.md`](docs/TESTING.md) |
| Every dependency, with its reason | [`docs/DEPENDENCIES.md`](docs/DEPENDENCIES.md) |
| Running, configuring, watching and resetting the stack; troubleshooting | [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) |
| Architecture and decisions | [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md), [`docs/adr/`](docs/adr/) |

## 🎓 Academic Context

This platform is the reference implementation for my Master's dissertation,
*"Event-Driven Data Product Architecture: Active Metadata and Federated
Governance,"* developed at the Institute of Mathematics and Statistics (IME),
University of São Paulo (2026).

**Author:** Thales Vieira e Silva Lobo de Almeida
**Advisor:** Prof.ª Dr.ª Kelly Rosa Braghetto
**Program:** Computer Science, IME-USP

## 📄 License

See the [LICENSE](./LICENSE) file for details.
