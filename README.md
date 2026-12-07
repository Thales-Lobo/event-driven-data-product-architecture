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
- [🏷️ Metadata Standards](#️-metadata-standards)
- [📂 Project Structure](#-project-structure)
- [📋 Prerequisites](#-prerequisites)
- [⚡ Getting Started](#-getting-started)
- [🔭 One-Key Observability Workflow (VS Code)](#-one-key-observability-workflow-vs-code)
- [📡 API Reference](#-api-reference)
- [📈 Observability & Tooling](#-observability--tooling)
- [📊 Walkthrough: The GDP Case Study](#-walkthrough-the-gdp-case-study)
- [🔄 Simulating New Data Arriving](#-simulating-new-data-arriving)
- [🔍 Manual Observability (without VS Code)](#-manual-observability-without-vs-code)
- [🔧 Environment Variables](#-environment-variables)
- [💻 Development](#-development)
- [🐛 Troubleshooting](#-troubleshooting)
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
a single line of `domain/`. See [Metadata Standards](#️-metadata-standards).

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
    Recalc -- reads latest deps --> BD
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
> See [🐛 Troubleshooting](#-troubleshooting) and the in-repo docstrings for the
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
| **Prospective Provenance** | The `data_product_definition` — *what should happen*. Published as `prov:Plan` / `provone:Program` / OpenLineage `Job`. It is executable: the orchestrator reads it to decide what to recompute. |
| **Retrospective Provenance** | Each `data_product` version — *what actually happened*, once. Published as `prov:Activity` / `provone:Execution` / OpenLineage `Run`. |
| **Standards at the Edges** | Standard vocabularies are a representation concern, projected at the publication boundary (`adapters/standards/`). Adopting them required **zero** changes to `domain/`. |

## 🏷️ Metadata Standards

The internal model stays optimized for computational governance (strict Pydantic
validation, immutability, monotonic versioning). Interoperability is achieved by
**projecting** that model onto established vocabularies at the publication
boundary — never by reshaping the domain.

### Which standard covers which dimension

No single standard covers all four metadata dimensions. That is the finding, not
a limitation:

| Dimension | Standard | Concrete mapping |
|---|---|---|
| `technical` | DCAT 3 + DCMI | `storage_format`→`dcat:mediaType`, `schema_version`→`dct:conformsTo` |
| `operational` | **partial gap** | `update_frequency`→`dct:accrualPeriodicity`, `last_refresh`→`dct:modified`, `data_quality_score`→`dqv:QualityMeasurement`; `quality_status`→ own `edp:` term |
| `business` | Dublin Core / schema.org | `description`→`dct:description`, `semantic_tags`→`dcat:keyword`, `domain`→`dcat:theme` (a `skos:Concept`, not a string) |
| `governance` | DCAT-AP + ODRL | `owner_domain`→`dct:publisher`, `sensitivity_level`→`dct:accessRights` (EU Authority Table), `access_control`→`odrl:hasPolicy` |
| `provenance` | **W3C PROV-O** | `extraction_timestamp`→`prov:generatedAtTime`, `raw_data_pointer`→`prov:atLocation` |
| `composition_lineage` | **PROV-O + OpenLineage** | each entry → one `prov:qualifiedUsage` (`prov:Usage` with `prov:entity` + `prov:atTime`) |
| `rule_id` + `rule_version` | **PROV-O `prov:Plan`** | `prov:qualifiedAssociation` → `prov:hadPlan` |
| `triggered_by` | **PROV-O `prov:wasStartedBy`** | the Kafka message itself, as a first-class `prov:Entity` |

The rule that *"metadata stores the rule id and version, never the formula
itself"* is literally PROV's `prov:Plan` concept. And modelling the
`base_data.updated` message as a `prov:Entity` makes the event-driven control
plane auditable: the graph records not only what a value was computed *from*,
but what caused it to be computed *at all* — something a batch pipeline
harvested by a lineage scanner cannot express.

### Where we deliberately do **not** follow a standard

1. **The persistence model.** Storing RDF as the primary representation would
   destroy JSONB queryability and the strict validation that *is* the
   contribution. Standards are an adapter concern.
2. **The internal Kafka contracts.** These are control-plane messages tuned for
   triggering behaviour, not descriptions.
3. **The four-dimension taxonomy.** No standard treats *operational* metadata as
   a first-class dimension. Own terms are minted under `edp:` and declared in the
   same `@context` — exactly the mechanism DCAT-AP itself uses.

### Zero-restructuring interoperability

Any native endpoint accepts `?profile=jsonld`, which returns the **identical**
payload plus three keys:

```bash
curl -s 'http://localhost:8001/data-products/monthly_gdp?profile=jsonld' | jq 'keys'
# the native keys, plus exactly: "@context", "@id", "@type"
```

Nothing is renamed, removed or reordered. The document became RDF because the
`@context` declares what its existing keys mean.

### Verifying the claim

```bash
uv run python scripts/validate_standards.py
```

Parses every published document with an **independent** RDF implementation
(rdflib) and runs a SPARQL query answering the auditor's question — which exact
upstream versions, read at which instants, under which rule version, triggered
by what — using nothing but the HTTP response.

### Standards adopted, and why (adoption is honest)

| Standard | Status | Verdict here |
|---|---|---|
| [DCAT 3](https://www.w3.org/TR/vocab-dcat-3/) | W3C Rec (Aug 2024) | ✅ backbone — `dcat:DatasetSeries` models "one asset, many immutable releases" exactly |
| [Dublin Core](https://www.dublincore.org/specifications/dublin-core/dcmi-terms/) | ISO 15836 | ✅ as vocabulary inside DCAT, never standalone |
| [schema.org](https://schema.org/Dataset) | de facto | ✅ web discovery (Google Dataset Search indexes it) |
| [JSON-LD 1.1](https://www.w3.org/TR/json-ld11/) | W3C Rec | ✅ the mechanism, not a vocabulary |
| [W3C PROV-O](https://www.w3.org/TR/prov-o/) | W3C Rec | ✅ semantic provenance |
| [OpenLineage](https://openlineage.io/) | LF AI & Data | ✅ operational lineage — what industry tooling actually reads |
| [ProvONE](https://github.com/DataONEorg/sem-prov-ontologies/tree/main/provenance/ProvONE) | DataONE, ~2016 | ⚠️ conceptual model adopted (prospective/retrospective), spec is niche and never became a W3C standard — classes emitted as an optional profile *on top of* PROV-O |
| [DQV](https://www.w3.org/TR/vocab-dqv/) | W3C **Note** | ⚠️ weakest link in the stack; used because DCAT-AP uses it |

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

### Ports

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

## 📡 API Reference

### Ingestion container — `http://localhost:8000`

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Liveness probe |
| `GET` | `/metrics` | Prometheus metrics |
| `GET` | `/connectors` | List available source connectors |
| `POST` | `/ingest/{connector_name}` | Run a connector, persist a Base Data version, emit `base_data.updated` |

Available connectors: `csv_industrial`, `txt_services`, `api_industrial`,
`api_industrial_revision`.

### Catalog container — `http://localhost:8001`

Native representations (add `?profile=jsonld` to any of them for the identical
payload plus `@context`/`@id`/`@type`):

| Method | Path | Description |
|---|---|---|
| `GET` | `/base-data` · `/data-products` | Discovery listings |
| `GET` | `/base-data/{id}` | Latest version + full metadata |
| `GET` | `/base-data/{id}/versions` · `/versions/{v}` | Full history · one citable version |
| `GET` | `/data-products/{id}` | Latest computed version + `composition_lineage` |
| `GET` | `/data-products/{id}/history` · `/versions/{v}` | Auditable trail · one version |

Standard projections (all served as `application/ld+json`):

| Method | Path | Standard |
|---|---|---|
| `GET` | `/context.jsonld` | The platform's JSON-LD `@context`, dereferenceable |
| `GET` | `/catalog` | DCAT 3 `Catalog` — one document for a harvester |
| `GET` | `/{base-data\|data-products}/{id}/dcat` | DCAT 3 `DatasetSeries` |
| `GET` | `/{base-data\|data-products}/{id}/versions/{v}/dcat` | DCAT 3 `Dataset` |
| `GET` | `/{base-data\|data-products}/{id}/prov` | W3C PROV-O bundle (latest) |
| `GET` | `/{base-data\|data-products}/{id}/versions/{v}/prov` | PROV-O for **one specific execution** |
| `GET` | `/{base-data\|data-products}/{id}/schema-org` | schema.org `Dataset` |
| `GET` | `/data-products/{id}/definition` | **Prospective** provenance: `prov:Plan` / `provone:Program` |
| `GET` | `/data-products/{id}/openlineage` | The exact `RunEvent` posted to Marquez |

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

## 📊 Walkthrough: The GDP Case Study

The formula (dissertation Eq. 4.1): `GDP = 0.4 × industrial_production + 0.6 × services_revenue`

```bash
# 1) Ingest both dependencies of monthly_gdp
curl -X POST http://localhost:8000/ingest/csv_industrial   # → base_industrial_production v1 = 112.5
curl -X POST http://localhost:8000/ingest/txt_services      # → base_services_revenue v1 = 340.8

# 2) The orchestrator reacts automatically — check the computed product
#    (reads are served by the catalog container, on :8001)
curl http://localhost:8001/data-products/monthly_gdp
```

Expected result: `GDP v1 = 0.4×112.5 + 0.6×340.8 = 249.48`, with
`composition_lineage = [base_industrial_production@v1, base_services_revenue@v1]`.

```bash
# 3) A fresh industrial-production reading arrives via the mock API
curl -X POST http://localhost:8000/ingest/api_industrial     # → base_industrial_production v2 = 121.7

# 4) monthly_gdp recalculates on its own — no manual trigger
curl http://localhost:8001/data-products/monthly_gdp
```

Expected result: `GDP v2 = 0.4×121.7 + 0.6×340.8 = 253.16`, with lineage now
pointing to `base_industrial_production@v2` (the new reading) while
`base_services_revenue@v1` stays unchanged (it wasn't updated) — proof that
the lineage tracks *exactly* which versions fed each computation.

```bash
# 5) Full auditable history
curl http://localhost:8001/data-products/monthly_gdp/history

# 6) The same execution, as W3C PROV-O — which exact versions, read when,
#    under which rule version, triggered by which event
curl http://localhost:8001/data-products/monthly_gdp/versions/2/prov
```

Or simply run `uv run python scripts/trigger_demo.py`, which performs all of
the above and prints a formatted summary.

## 🔄 Simulating New Data Arriving

**File-backed sources (`csv_industrial`, `txt_services`):** append a new row
to the underlying file, then rebuild and re-ingest — the connectors always
read the *last* row.

```bash
echo "2026-02,118.9" >> data/industrial_production.csv
docker compose build --no-cache api orchestrator && docker compose up -d
curl -X POST http://localhost:8000/ingest/csv_industrial
```

**Mock API sources (`api_industrial`, `api_industrial_revision`):** each is one canned
reading registered in `src/datamesh/adapters/sources/registry.py`: industrial production for
2026-02 (121.7), and a revised figure for 2026-01 (113.0). The revision is a new version of a
period that already has data, the retroactive-correction case of ADR 0003; the end-to-end test
uses it. Another reading is another registration of the same class, with no new code.

## 🔍 Manual Observability (without VS Code)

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

## 🔧 Environment Variables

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

## 💻 Development

```bash
uv sync --all-extras                          # dev dependencies (ruff, mypy, rdflib)
uv run ruff check .                           # lint
uv run mypy src                               # strict type checking (see [tool.mypy])
uv run python scripts/validate_standards.py   # published docs parse as valid RDF
```

After **any** change under `src/`, rebuild all three application containers —
compose silently reuses a stale image otherwise:

```bash
docker compose build --no-cache api orchestrator catalog && docker compose up -d
```

## 🐛 Troubleshooting

**`500 Internal Server Error` on `/ingest/csv_industrial` — "CSV source is empty"**
The `data/*.csv` / `data/*.txt` mock files are missing or empty inside the
built image. Confirm their content on the host, then force a clean rebuild
(the image caches the `COPY data ./data` layer):

```bash
cat data/industrial_production.csv    # should NOT be empty
docker compose build --no-cache api orchestrator
docker compose up -d
```

**`monthly_gdp` never appears / stays 404**
It needs *both* dependencies ingested at least once. Check
`GET /base-data/base_industrial_production` and
`GET /base-data/base_services_revenue` — if either 404s, ingest it first.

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
docker compose build --no-cache api orchestrator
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

## 🎓 Academic Context

This platform is the reference implementation for my Master's dissertation,
*"Event-Driven Data Product Architecture: Active Metadata and Federated
Governance,"* developed at the Institute of Mathematics and Statistics (IME),
University of São Paulo (2026).

The platform additionally demonstrates that a bespoke, strictly-validated
metadata model can be published through established standards — DCAT 3, Dublin
Core, schema.org, W3C PROV-O and OpenLineage — **without altering the domain
model**, and that the prospective/retrospective provenance distinction (ProvONE,
OpenLineage `Job`/`Run`) is already enforced structurally by the separation
between a Data Product's *definition* and its versioned *records*.

**Author:** Thales Vieira e Silva Lobo de Almeida
**Advisor:** Prof.ª Dr.ª Kelly Rosa Braghetto
**Program:** Computer Science, IME-USP

## 📄 License

See the [LICENSE](./LICENSE) file for details.
