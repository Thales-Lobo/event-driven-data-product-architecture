# Architecture

How the platform is built, and why. The specification is the qualification text, distilled in
[`DISSERTATION_CONTEXT.md`](DISSERTATION_CONTEXT.md). Where this design departs from it is recorded in
[`DIVERGENCE_LOG.md`](DIVERGENCE_LOG.md) (`D-0NN` below), and decisions are recorded in [`adr/`](adr/).
The README keeps the API reference and the GDP walkthrough.

## Three planes, one image

The application is one Docker image run as three processes. The split is by **plane**, not by entity
(ADR 0001, D-001):

| Container | Plane | Kafka | HTTP | Writes | Scales with |
|---|---|---|---|---|---|
| `api` | ingestion | produces only | `:8000` | Base Data, definitions | number and frequency of sources |
| `orchestrator` | control | consumes only | metrics port `:9100` only | Data Products | product fan-out |
| `catalog` | publication | **none** | `:8001` | never writes data | consumer query volume |

```mermaid
flowchart LR
    SRC[("Sources<br/>CSV · TXT · API")] --> API
    subgraph API["api · ingestion plane"]
        CON["Connectors<br/>adapters/sources"] --> ING["IngestionService"]
    end
    ING -- "1 · INSERT version" --> BD[("base_data")]
    ING -- "2 · base_data.updated<br/>key = base_data_id" --> K{{Kafka}}
    K --> ORC
    subgraph ORC["orchestrator · control plane"]
        REC["ProductRecalculationService<br/>+ rule registry"]
    end
    REC -- "reads definitions + inputs for the event's period" --> DEF[("data_product_definition")]
    REC -- "3 · INSERT version + lineage" --> DP[("data_product")]
    REC -- "4 · data_product.recalculated" --> K
    BD & DP & DEF --> CAT
    subgraph CAT["catalog · publication plane"]
        PUB["CatalogService<br/>+ adapters/standards"]
    end
    PUB -- "native JSON · DCAT · PROV-O · schema.org" --> CONS(["Consumers · harvesters · auditors"])
    ING & REC -.->|"OpenLineage (fail-open)"| MQ["Marquez"]
    BD & DP -.->|"governed views"| MB["Metabase (bi_reader)"]
```

Why three: each plane changes and scales for a different reason. The catalog has no broker
dependency, so a Kafka outage degrades *reactivity* but not *discovery or audit*. Because it never
writes data, a harvester crawling it can never contend with ingestion.

### Mapping to Figure 4.1 of the qualification

| Fig. 4.1 container | Here | Note |
|---|---|---|
| Ingestion Service + Refinement Service | `api`: connectors + `IngestionService` | capture and normalization in one step (D-007) |
| Raw Data Lake | not implemented | `raw_data_pointer` only (D-007, #36) |
| Base Data Storage, Data Product Storage | Postgres tables `base_data`, `data_product` | append-only versions (D-003) |
| Metadata Catalog | JSONB columns + `data_product_definition` | one consolidated store (§4.7.2) |
| Message Broker | Kafka (KRaft) | D-002 |
| Governance Orchestrator + Transformation Engine | `orchestrator` | validation happens at every write (D-017) |
| API Catalog (Swagger) | `catalog` (OpenAPI + standards projections) | D-013 |
| Web UI Platform | not implemented | M4 explorer (#42) |

## Layers

Domain-driven layering with one dependency direction. Breaking it breaks the dissertation's
structural argument that standards and infrastructure are swappable around a stable domain.

| Package | May import | Holds |
|---|---|---|
| `domain/` | pydantic, stdlib | metadata model, events, ingestion contract |
| `infrastructure/` | `domain`, `config`, drivers | SQLModel tables, engine, Kafka producer, OpenLineage transport, metrics, views |
| `application/` | `domain`, `infrastructure`, `adapters` | use cases (ingest, recalculate, catalog reads), rule registry |
| `adapters/sources/` | `domain` | inbound connectors: CSV, TXT, mock API |
| `adapters/standards/` | `domain` | outbound projections: JSON-LD context, DCAT 3, PROV-O, schema.org, OpenLineage |
| `api/`, `orchestrator/`, `catalog/` | `application` (+ infrastructure to wire it) | process entrypoints, composition roots |

## Data and metadata

- **Immutable versions.** `base_data` and `data_product` rows are never updated. Each change INSERTs a
  row with the next integer `version`, unique per `(id, version)` (D-003).
- **Prospective vs retrospective.** `data_product_definition` says what *should* run: dependencies,
  `rule_id`, `rule_version`, business and governance metadata. The orchestrator executes it, and
  the catalog publishes it as `prov:Plan`. Each `data_product` row records what *did* run.
- **Four dimensions + provenance** in JSONB, validated by Pydantic models with `extra="forbid"`
  before persistence (D-004, D-008). `technical`, `operational`, `business` and `governance` blocks;
  Base Data adds `provenance`. Products add `composition_lineage` (`min_length=1`: exact upstream
  id, version and timestamp), `rule_id`, `rule_version` and `triggered_by[_version]` (D-005).
- **Reference periods** (ADR 0003, D-021, D-022). `reference_period` is a `YYYY-MM` month. Base
  Data and products are identified by `(id, reference_period, version)`, so a retroactive
  correction is a new version of the old period. An event for period P recomputes P only, from
  each input's latest version for P, and skips the product when an input has none; a validator
  rejects lineage from another period. URIs, run ids and the DCAT 3 shape follow the key: a
  `dcat:DatasetSeries` per asset, a `dcat:Dataset` per period, its revisions as versions.
- **Rules** live in `application/business_rules.py`, keyed by `(rule_id, rule_version)`. Metadata
  stores the id and version, never the formula. A registered version is immutable, versions of one
  rule coexist, and an unregistered version fails at API startup and at recalculation (D-019).
- **Consumption port.** Views derived from `sensitivity_level` plus a `bi_reader` role that cannot
  read the base tables: restricted assets are unreachable, not merely labelled (D-012).

## Control plane

```mermaid
sequenceDiagram
    participant I as api · IngestionService
    participant P as Postgres
    participant K as Kafka
    participant O as orchestrator
    participant M as Marquez
    I->>P: INSERT base_data (id, P, vN) (commit)
    I->>K: base_data.updated {id, P, vN} key=id
    I-->>M: OpenLineage START/COMPLETE (fail-open)
    K->>O: deliver (consumer group, manual commit)
    O->>P: definitions subscribing to id, each input's latest version for P
    O->>P: INSERT data_product vM + composition_lineage (commit)
    O->>K: data_product.recalculated key=product_id
    O-->>M: OpenLineage START/COMPLETE (fail-open)
    O->>K: commit offset (only after success)
```

- **Ordering is commit → Kafka → OpenLineage.** Events are control-plane facts and are published only
  once the data they announce is durable. Lineage is descriptive and is emitted last, fail-open.
- **Keys = entity id**, so per-entity ordering holds across 3 partitions.
- **At-least-once:** an offset is committed only for the record just processed, never
  automatically. A failed event is retried in place: its partition is rewound to it and read again
  after `ORCHESTRATOR_RETRY_PAUSE_SECONDS`, so nothing after it on that partition (same key) runs
  first and no commit can skip it (D-020). The cost is head-of-line blocking: an event that always
  fails holds its partition until the M5 dead-letter policy (#49). Still open: publish-after-commit
  is not transactional (#48), and redelivery can mint a duplicate version (#49).
- **No silent zeros:** a product with a missing input is skipped and counted in
  `datamesh_recalculations_skipped_total`.

## Identity and standards

Every asset, version, run, plan and agent has a stable URI under `CATALOG_BASE_URI`
(`adapters/standards/identity.py`). Run URIs are derived from `(entity_id, version)`, and the
OpenLineage `runId` is the UUIDv5 of that URI, so PROV-O and OpenLineage share identity and
re-emission is idempotent (D-014). Standards are projections at the boundary: adopting them required
no change to `domain/` (D-013). The M2 ADR (#23) decides the remaining mappings (CloudEvents, ODPS or
ODCS, SDMX or DDI, JSON Schema).

## Observability

Prometheus scrapes the three planes. The headline metric is `datamesh_control_plane_latency_seconds`,
the event-to-product latency the qualification asks to measure (§4.10.1). Grafana shows it from a
provisioned dashboard, and `v_control_plane_timeline` exposes the same figure in SQL. Marquez renders
the OpenLineage graph. The M4 ADR (#39) decides the rest.
