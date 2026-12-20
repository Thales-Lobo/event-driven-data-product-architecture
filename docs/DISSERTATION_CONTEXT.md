# Dissertation context

**Question:** what does the qualification specify? **Reader:** anyone checking the implementation
against the dissertation without opening the PDF, the agent first among them.

Distilled from [`thesis/qualification.pdf`](thesis/qualification.pdf), the approved qualifying-examination
text (IME-USP, May 2026, CC BY 4.0). This is the routine reference: open the PDF only for a specific
section. `§` is the section and `p.` is the **printed** page number (PDF page = printed page + 12).
Where the implementation departs from the text, see [`DIVERGENCE_LOG.md`](DIVERGENCE_LOG.md).

## Identity

- **Title:** *Event-Driven Data Product Architecture: Active metadata and federated governance.*
- **Author:** Thales Vieira e Silva Lobo de Almeida. **Advisor:** Prof.ª Dr.ª Kelly Rosa Braghetto.
  **Program:** Computer Science, IME-USP.
- **Partner / validation environment:** Fundação SEADE (São Paulo state statistics agency), "to
  demonstrate the technical viability and institutional utility of the proposal" (Abstract). Withdrawn
  with the institutional utility it was to show (D-052, D-058): no institution takes part.
- **Case study:** the Gross Domestic Product (GDP) of the State of São Paulo, with real
  socio-economic data (Abstract; §1.2, p. 2).

## Scope: read this before writing about it

**The qualification is ambiguous about its scope, and the project adopts one reading** (maintainer,
2026-12-16; D-051):

> The architecture is general. A public institution is where it is validated, because public data is a
> demanding test: independent departments, constant revision, and openness in tension with privacy.

Since 2026-12-19 (D-052) that validation is a public institution's case, the GDP indicator, on public data.
The institution takes no part, and no domain practitioner reviews the work.

| Reading | What the text says |
|---|---|
| **General** (adopted) | Abstract: "a reference architecture" for "complex and highly heterogeneous digital ecosystems", with SEADE as "a partner validation environment". §1.2 (p. 2): SEADE is "an excellent testbed", and the GDP "a strict stress test" |
| **For the public sector** | §1.1 (p. 1): "data products in public environments". §1.2 (p. 1–2), the main objective: "across large-scale public environments"; the goals: "public sector data", "tailored for government data". §1.3 (p. 2): "decentralized data management in the public sector". §3.5 (p. 16–17): "tailored for complex public sector environments" |

- The second reading is in more places than one phrase, the main objective among them. The dissertation
  rewrites all of them, not only §1.2.
- The sections below distil the qualification as it is, so they keep its public-sector wording.
- What in the implementation is specific to a sector, a country or the case, and where it lives, is in
  [`ARCHITECTURE.md`](ARCHITECTURE.md#scope-what-is-general-and-what-is-specific).

## Problem and gap

- Public institutions hold heterogeneous, siloed data with uneven sensitivity levels, poor
  discoverability and manual handling (§1.1, p. 1; §2.6, p. 8).
- Literature gap (§3.4–3.5, p. 14–17): requirements are rarely covered by one pragmatic solution;
  heavy niche stacks (blockchain) are overkill for agencies that "simply need reliable, asynchronous
  data synchronization". **Most prominent gap: the passive treatment of data pipelines.** Catalogs
  exist, but transformations stay on batch/ETL schedules, and traceability is "a retrospective map of
  what happened, rather than a proactive trigger for what should happen next".
- Proposed answer: structurally decouple **Base Data** preservation from **Data Product** business
  logic, and add an **event-driven messaging core** that turns passive metadata into an **active
  control plane** (§3.5, p. 16–17).

## Objectives and expected contributions

Objectives (§1.2, p. 1–2): evaluate metadata standards such as DCAT 3 for public-sector data; define a
unified metadata model with government-specific semantic extensions; evaluate the move from batch
pipelines to event-driven orchestration in which active metadata triggers transformations; propose a
programmatic discovery layer (API catalogs, e.g. Swagger) that formalizes products as contracts.

Expected contributions (§1.3, p. 2):

1. Architecture separating base-data preservation from business-logic encapsulation, driven by an
   event-based synchronization engine.
2. Metadata model: an evaluated domain-specific extension of **Dublin Core** (completeness, validity,
   usage restrictions), following Silva et al. (2024).
3. Event-driven orchestration analysis: replacing batch workflows lowers latency and keeps
   consistency.
4. Standardized discovery: a **"Data Shop"** interface over API catalogs mapping inter-product
   dependencies.
5. Operational observability: lifecycle events (schema evolution, access patterns) treated as
   first-class metadata for auditability.

Two of them no longer say this. Contribution 2 is a DCAT 3 profile (D-037). Contribution 3 is a
characterization of this system plus an analytical claim about schedules, with no measured reduction in
latency (D-047, D-050).

## Research questions (§3.1, p. 11–12)

| RQ | Question | Requirements |
|---|---|---|
| RQ1 | What characterizes a data product in a decentralized architecture? | OS, DI |
| RQ2 | What structure and lifecycle ensure autonomy and interoperability? (quantum; input/output/control ports) | IN, GV |
| RQ3 | How can federated governance be implemented and enforced technologically? | GV, SE, DQ |
| RQ4 | What must metadata capture, and which mechanisms ensure end-to-end traceability and automated operations? | TR, AU |

Literature answers (§3.5, p. 16): a data product is a "managed artifact" / architectural quantum
(data + code + metadata + infrastructure); standardized input/output/control ports; Policy-as-Code
(sidecar, transitive PII tagging); metadata must be *active*: semantic enrichment, strict versioning,
explicit end-to-end lineage links.

## Architectural requirements (§2.7, p. 8–10)

| Code | Requirement | Type | Essence |
|---|---|---|---|
| DI | Discoverability | FR | Searchable self-serve catalog driven by rich metadata |
| TR | Traceability | FR | End-to-end lineage from product back to raw base data; prove which data versions **and** rule versions produced an output |
| DQ | Data Quality | FR | Automated capture/exposure of quality metrics, validations, status before consumption |
| AU | Automation | FR | Control plane reacts autonomously; active metadata triggers downstream recalculation via events |
| GV | Federated Governance | FR | Global policies executed locally by each domain's products |
| OS | Organizational Scalability | NFR | Onboard domains, teams and products without bottlenecks |
| DS | Data Scalability | NFR | Volume, velocity, variety across storage engines |
| IN | Interoperability | NFR | Standardized interfaces and shared semantic models (DCAT 3 extensions) |
| SE | Security | NFR | Granular access control; share consolidated indicators without exposing sensitive raw inputs (LGPD) |

## Core concepts (Ch. 2)

- **Data Mesh pillars** (§2.2, p. 5): domain ownership, data as a product, self-serve platform,
  federated computational governance. Focus of this work: products, metadata, governance — the
  "connective tissue".
- **Data product** (§2.3, p. 6): discoverable, addressable, trustworthy, self-describing; scope is a
  managerial decision (partition, collection, or view); **metadata is a functional interface**, not a
  descriptive afterthought.
- **Four metadata dimensions** (§2.4, p. 6–7): **Technical** (schema, types, storage), **Operational**
  (freshness, update frequency, observability, health), **Business** (context, ownership,
  terminology), **Governance** (access control, compliance markers, versioning history). Plus
  **provenance** (origin and transformation logic; Simmhan et al., 2005) for auditability and
  reproducibility.
- **Standards** (§2.5, p. 7): DCAT 3 for datasets, services and distributions; Dublin Core extended
  with public-sector descriptors (Silva et al., 2024).
- **Federated governance and the control plane** (§2.6, p. 8): a central orchestrator does not
  centralize data; it automates policy enforcement, monitors cross-product dependencies and
  **validates metadata compliance at ingestion**; policies must separate internal restricted data
  from cross-department or public data.

## Proposed architecture (Ch. 4)

- **Base Data layer** (§4.1, p. 19): Data-Lake-like, near-original structure and semantics, the
  "source of truth"; no premature global schema.
- **Data Product layer** (§4.2, p. 19–20): a product = one or more Base Data sets + a collection of
  business rules; curated, analytics-ready, strictly governed; the same base data feeds many products.
- **Composability** (§4.3, p. 20): products may consume other products; governance policies and
  metadata standards are **inherited** through the lifecycle.
- **Base Data metadata, Listing 4.1** (§4.4.1, p. 20–21): `base_data_id` (version embedded, e.g.
  `base_industrial_production_v1`); `technical_metadata` {source_system, storage_format=parquet,
  compression=snappy, schema_version}; `business_metadata` {semantic_tags, description}; `provenance`
  {extraction_timestamp, reference_period, raw_data_pointer → raw zone}; `governance` {owner_domain,
  update_frequency, sensitivity_level, quality_status}. Provenance → TR, business → DI,
  technical → AU, governance → DQ.
- **Data Product metadata, Listing 4.2** (§4.4.2, p. 21–22): `product_id`, `version` ("2026.03.A");
  `business_metadata` {domain, description}; **`composition_lineage`** [{base_id, timestamp_used}];
  `business_logic` {rule_id, rule_version, last_rule_update}; `operational` {last_refresh, status,
  data_quality_score}; `governance` {access_control, compliance_tags}. The metadata **stores the rule
  version, never the formula**. A retroactive correction of an input is detected through the lineage
  and triggers recalculation. The quality score lets consumers access only products above a threshold.
  Governance markers tell the API gateways how to route and restrict queries.
- **GDP rule, Eq. 4.1** (p. 21): `GDP_v = α·I + β·S`, α = 0.4, β = 0.6 (I = industrial production,
  S = services revenue); rule `calc_gdp_weighted_avg` v2.1.
- **Access control** (§4.4.3, p. 22–23): write permissions for domain producers vs consumption
  permissions; optional per-resource access groups in the metadata; a consolidated indicator (GDP)
  is readable without permission on its sensitive inputs.
- **Validation** (§4.4.4, p. 23): computational, not organizational. **JSON Schema** against a
  central schema registry (orchestrator engine or e.g. a Kafka Schema Registry) before persisting or
  publishing, for "a Base Data update or a new Data Product rule" alike; provenance and
  composition_lineage mandatory; timestamps in ISO formats. "If a domain attempts to register or
  update a data product with malformed metadata or missing compliance tags", the control plane
  rejects the request (D-039, D-040, D-041).
- **Ingestion and refinement** (§4.5, p. 23–24): (1) **raw data preservation**, an immutable copy
  exactly as received, enabling full lineage reconstruction and reprocessing without re-extraction;
  (2) **minimum coherence formatting**: schema normalization, technical cleansing (invalid characters,
  obvious duplicates), metadata enrichment (extraction id, raw path). No business rules here.
- **Messaging** (§4.6, p. 24–26): a broker (Kafka, RabbitMQ, SNS/SQS) replaces polling. The event
  carries the updated resource id and the new version's timestamp; the producer does not know its
  dependents. GDP flow: **Trigger** (refinement finished) → **Event** `base_data_updated` →
  **Reaction** (orchestrator finds dependent products via the metadata catalog) → **Consistency**
  (new product version registered, consumers notified). On failure the message returns to the queue:
  a product is never "orphaned" from an update.
- **Persistence** (§4.7, p. 26–27): snapshot vs event-sourced versioning; proposal is **hybrid**
  (granular timestamps for metadata and lineage, snapshots for large-query performance), aiming at
  **re-runability**: why did indicator X have value Y on date Z. Raw data in a lake or file system;
  Base Data and products relational (**PostgreSQL**, JSONB for metadata); metadata catalog consolidated
  in one system; polyglot persistence out of scope.
- **Discovery** (§4.8, p. 27–28): API catalog with **Swagger/OpenAPI** as the machine-readable
  contract ("Data Shop", Karkoňková 2024); polymorphic views (nested vs flattened); consumption chains
  through API contracts, not database connections; a future **web UI** portal.
- **Figure 4.1** (p. 29), C4 container view: Data Providers → *Ingestion Service* → *Raw Data Lake*;
  *Refinement Service* (basic ETL, normalization) → *Base Data Storage*, records provenance in the
  *Metadata Catalog*, publishes the "Updated" event to the *Message Broker* → *Governance
  Orchestrator* (enforces update policies) → *Transformation Engine* (reads rules, lineage and Base
  Data; saves to *Data Product Storage*) → *API Catalog* (Swagger) ← *Web UI Platform* ← End User.

## Evaluation (§4.10, p. 28–29; §5.3, p. 33)

- **Load:** push the broker and PostgreSQL with concurrent ingestion to find the breaking point.
- **Latency:** "event-to-product" time, from Base Data update to finished product recalculation.
- **GDP case study with real data** (which series:
  [`evaluation/`](evaluation/README.md#the-case-studys-real-data)): functional verification (triggers
  fire, lineage history kept); stakeholder alignment with SEADE domain experts (business rules, Base vs
  Product separation, data sovereignty, transparency), withdrawn by D-052.
- **System validation:** behaviour under a **retroactive correction** of a Base Data source: does GDP
  react, recalculate and update its governance metadata without human intervention? Also schema
  changes and lineage audits (Phase 4).
- **Architectural review** against the nine requirements.

## Roadmap (Ch. 5, p. 31–33)

Governance-first, four phases over 12 months (2025–2026): (1) structural and metadata modeling,
including the definitive JSON/YAML metadata schema and the GDP model; (2) PostgreSQL and broker setup;
(3) real SEADE data (the series are IBGE's, taken from IBGE: D-053), automated GDP orchestration,
tracing analysis of the lineage array;
(4) validation scenarios and architectural review. Dissemination: an intermediate paper and a journal
article (IEEE, ACM or data-engineering venues).

## Literature anchors (Ch. 3)

- Dehghani (2022): Data Mesh origin and its four pillars.
- Goedegebuure et al. (2024, ACM CSUR): products as architectural quanta; Policy-as-Code via active
  metadata; source-aligned vs aggregate products; **pub/sub topics as product interfaces**. Most useful
  reference.
- Wider et al. (2023, ICWS): input/output/control ports; sidecar policy enforcement; transitive PII
  tagging.
- Dolhopolov et al. (2024): federated governance on blockchain + Kubernetes; "data product quantum";
  metadata needs versioning, usage tracking, lineage.
- Werf et al. (2024): ArchiMate reference architecture, four mesh archetypes.
- Karkoňková (2024): eight-stage product lifecycle; the "Data Shop".
- Blohm et al. (2024): mesh (organizational) vs fabric (metadata automation); product as managed
  artifact.
- Silva et al. (2024, SBBD): Dublin Core extension for government data sources, 31 elements. The
  qualification's entry names the wrong co-authors and pages: the paper is by Silva, Santos, Jochem,
  Fleck, Mello, Dorneles and Fileto, pp. 876–882 (D-027).
- W3C (2024): DCAT 3. Simmhan et al. (2005): provenance survey.

## Vocabulary to keep

Base Data · Data Product · composition lineage · active metadata · control plane · governance
orchestrator · transformation engine · raw data preservation · minimum coherence formatting ·
Data Shop · event-to-product latency · re-runability · retroactive correction · federated
computational governance.
