# Architecture

**Question:** how is the platform built, and why that way? **Reader:** the examining committee,
and anyone judging the design or changing it. It is source material for the dissertation's
architecture chapter (the qualification's Ch. 4). The specification is the qualification, distilled
in [`DISSERTATION_CONTEXT.md`](DISSERTATION_CONTEXT.md); where this design departs from it is in
[`DIVERGENCE_LOG.md`](DIVERGENCE_LOG.md) (`D-0NN` below); decisions are in [`adr/`](adr/).

## Concepts

The vocabulary the rest of this document uses: what each term became in the code, and where it is
defined (a qualification section, or the decision that introduced it).

| Term | Here | Defined in |
|---|---|---|
| **Base Data** | An immutable, versioned reading from one external source, kept close to its original form (e.g. `base_industrial_production`) | §4.1 |
| **Data Product** | An immutable, versioned composition of Base Data by a versioned business rule (e.g. `monthly_gdp` by `calc_gdp_weighted_avg` v2.1) | §4.2 |
| **Reference period** | The month a version is about (`YYYY-MM`). A version is keyed by `(id, reference_period, version)`, so a correction is a new version of its period | Listing 4.1's `reference_period`; ADR 0003 |
| **Four metadata dimensions** | Technical, operational, business and governance blocks, plus provenance on Base Data, each validated with `extra="forbid"` before it is stored | §2.4, §4.4 |
| **Composition lineage** | The exact input id, reference period, version and `timestamp_used` a product version was computed from; at least one entry, or the product is invalid | §4.4.2 |
| **Active metadata** | Metadata that *starts* a computation (a product declares its inputs; an input's new version triggers the product) rather than only describing one afterwards | §3.5; requirement AU (§2.7) |
| **Control plane** | The orchestrator: it consumes `base_data.updated` and recomputes each dependent product, with no human step | §2.6, §4.6 |
| **Plane** | One process with one responsibility (ingestion, control, publication), from one shared image | ADR 0001, D-001 |

## Scope: what is general, and what is specific

The architecture is general. A public institution's case is where it is validated, on public data and
without the institution taking part (D-051, D-052). Whatever belongs to
one sector, one country or the case study should therefore sit outside `domain/`, where another
deployment can replace it. Two things do not yet:

| Specific to | What | Where | Outside the domain? |
|---|---|---|---|
| One country | The LGPD's identifier, title and jurisdiction | `adapters/standards/namespaces.py` | yes |
| One country | The code `lgpd`, the only value of `Law`, and so the published schemas | `domain/metadata.py` | **no**: #214 |
| Open government data | The EU authority tables for access rights and frequency | `adapters/standards/namespaces.py` | yes |
| Statistical agencies | The RDF Data Cube and SDMX's concepts | `adapters/standards/datacube.py` | yes |
| The case study | The period is a month, `YYYY-MM`, and every record has one | `domain/metadata.py`, `ReferencePeriod` | **no**: ADR 0003, decision 6 |
| The case study | The GDP's rule, definition and sources | `application/business_rules.py`, `api/seed.py`, `adapters/sources/` | yes, though in code until #30 and #31 |

The second exception is not about the public sector, but it limits generality more than the first. A
product with a daily or a quarterly period does not fit, and neither does one with no period.

`tests/unit/test_architecture.py` fails when a term of a country, a sector or the case appears in the
domain's code, with `lgpd` as its one known exception.

## Three planes, one image

The application is one Docker image run as three processes. The split is by **plane**, not by entity
(ADR 0001, D-001):

| Container | Plane | Kafka | HTTP | Writes | Scales with |
|---|---|---|---|---|---|
| `api` | ingestion | produces only | `:8000` | Base Data, definitions | number and frequency of sources |
| `orchestrator` | control | consumes `base_data.updated`, produces `data_product.recalculated` | metrics port `:9100` only | Data Products | product fan-out |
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
| `application/` | `domain`, `config`, `infrastructure`, `adapters` | use cases (ingest, recalculate, catalog reads), rule registry |
| `adapters/sources/` | `domain` | inbound connectors: CSV, TXT, mock API |
| `adapters/standards/` | `domain` | outbound projections: JSON-LD context, DCAT 3, PROV-O, schema.org, OpenLineage, CloudEvents, JSON Schema |
| `api/`, `orchestrator/`, `catalog/` | any layer above, to wire it; never one another | process entrypoints, composition roots |

`tests/unit/test_architecture.py` reads every import in the package and fails on one this table
forbids. It also checks the plane rules: nothing the catalog loads reaches Kafka code, nothing the
api loads reaches a Kafka consumer, and nothing the orchestrator loads reaches a web framework.

## Data and metadata

- **Immutable versions.** `base_data` and `data_product` rows are never updated. Each change INSERTs a
  row with the next integer `version` of its reference period, unique per
  `(id, reference_period, version)` (D-003, ADR 0003).
- **Prospective vs retrospective.** `data_product_definition` says what *should* run: dependencies,
  `rule_id`, `rule_version`, business and governance metadata. The orchestrator executes it, and
  the catalog publishes it as `prov:Plan`. Each `data_product` row records what *did* run.
- **Four dimensions + provenance** in JSONB, validated by Pydantic models with `extra="forbid"`
  before persistence (D-004, D-008). `technical`, `operational`, `business` and `governance` blocks;
  Base Data adds `provenance`. Products add `composition_lineage` (`min_length=1`: exact upstream
  id, reference period, version, timestamp and laws), `rule_id`, `rule_version` and
  `triggered_by[_version]` (D-005).
- **Restrictions follow the lineage** (ADR 0012). A derived product is at least as restricted as its
  inputs, and weakening that needs a reason inside the version. Laws are the first application (ADR
  0011): a product version is under every law its input versions are under. Its definition can add a law,
  or stop an inherited one with a reason, which the version then records in `laws_not_inherited`. The
  orchestrator derives both at each recalculation, so a change in an input's laws reaches its products
  as any other change does: through the event of a new version. `sensitivity_level` is next (#203).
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
  read the base tables: restricted data is unreachable, not merely labelled (D-012). Each asset is
  governed by its own sensitivity. A restricted product has no row in any view. A restricted input
  of a visible product keeps its lineage edge (id, period, version) with its value withheld, so
  the audit trail stays complete without exposing the data (D-024). A test reads every view as
  `bi_reader` and fails on any restricted value.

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
- **The topology is declared, never auto-created** (#142, D-031). Each topic is declared with its
  partitions and replication factor in `infrastructure/kafka_topology.py`: `base_data.updated` and
  `data_product.recalculated`, 3 partitions each, replication factor 1 (one broker; a production
  cluster would declare 3, with `min.insync.replicas=2`). The api and the orchestrator apply the
  declaration at startup, before their producer or consumer starts, as each runs `init_db`:
  whichever starts first creates the topics, the other finds them. The broker's auto-creation is
  off, so an undeclared topic fails instead of appearing with defaults. A topic that exists unlike
  its declaration stops the process: it is never repaired in place, because adding partitions moves
  keys, and an entity's next event could overtake those still on its old partition.
- **Keys = entity id**, so per-entity ordering holds across the 3 partitions. On one partition it
  would hold whatever the key; on three it holds because of the key, which
  `tests/integration/test_topology.py` proves through the real ingestion path (it fails if the key
  is the period, or the period with the id). Three partitions are also how many orchestrator
  replicas one consumer group keeps busy. The producer is idempotent, so its own retries neither
  duplicate nor reorder an event.
- **Events are thin** (§4.6): each names one version's key and when it was written, never its
  value or its lineage. A consumer reads those from the version, which is durable before the event
  exists, so the version stays their one source (#24).
- **Events are CloudEvents** (ADR 0007): each message is a structured CloudEvent whose id is derived
  from the version announced, like a run's id. The envelope is added at the boundary
  (`adapters/standards/cloudevents.py`); the domain events do not know it.
- **Strict where data enters, open between planes** (ADR 0005): the ingestion payload is read
  closed, and every record and event is written closed. A plane reading what another wrote (the
  orchestrator reading events, the catalog reading records) discards members it does not know
  and validates the rest strictly, so a writer can add a member without stopping its readers.
  Every event's `dataschema` names the schema of its data (`docs/SPEC.md`).
- **At-least-once:** an offset is committed only for the record just processed, never
  automatically. A failed event is retried in place: its partition is rewound to it and read again
  after `ORCHESTRATOR_RETRY_PAUSE_SECONDS`, so nothing after it on that partition (same key) runs
  first and no commit can skip it (D-020). The cost is head-of-line blocking: an event that always
  fails holds its partition until the M5 dead-letter policy (#49). Still open: publish-after-commit
  is not transactional (#48), and redelivery can mint a duplicate version (#49).
- **No silent zeros:** a product with a missing input is skipped and counted in
  `datamesh_recalculations_skipped_total`.

## Identity and standards

Standards are projections computed at the publication boundary (`adapters/standards/`), never part
of the domain, which imports none of them and names none (D-013). Every resource has a URI, and a
run's identity is derived from the key of the version it produced, so PROV-O and OpenLineage name
one execution alike (D-014). How each dimension maps onto which standard, and where none fits, is
[`METADATA_STANDARDS.md`](METADATA_STANDARDS.md).

## Observability

The three planes expose Prometheus metrics; the headline is the event-to-product latency the
qualification asks to measure (§4.10.1). Lineage goes to Marquez as OpenLineage, fail-open, and BI
reads only the governed views. What each tool shows, and what the latency does and does not cover
today (#114), is [`OBSERVABILITY.md`](OBSERVABILITY.md). The M4 ADR (#39) decides the rest.
