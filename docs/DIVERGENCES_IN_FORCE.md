# Divergences in force

<!-- Generated from DIVERGENCE_LOG.md by scripts/export_divergences.py. Do not edit:
the record job fails when this file differs from what the script writes. -->

**Question:** what holds now, once later rows have superseded or corrected earlier
ones? **Reader:** the author writing a section of the dissertation, who needs the
current state without reading a chain.

[`DIVERGENCE_LOG.md`](DIVERGENCE_LOG.md) is the record, and it is append-only; this is
a view of it ([ADR 0008](adr/0008-the-record-changes-only-forward.md), decision 8).
Of its 61 rows, 58 are in force and 3 are superseded whole. A row in
force may still have a part superseded or corrected by a later row, or its gap closed,
and its entry says which. Each row's research question and dissertation section are
in [`THESIS_MAP.md`](THESIS_MAP.md).

## By qualification section

| Section | Rows in force |
|---|---|
| §1.1 | [D-051](#d-051) |
| §1.2 | [D-013](#d-013), [D-028](#d-028), [D-047](#d-047), [D-051](#d-051) |
| §1.3 | [D-015](#d-015), [D-027](#d-027), [D-037](#d-037), [D-047](#d-047), [D-050](#d-050), [D-051](#d-051) |
| §2.4 | [D-032](#d-032) |
| §2.5 | [D-013](#d-013), [D-027](#d-027), [D-034](#d-034), [D-037](#d-037) |
| §2.6 | [D-017](#d-017), [D-043](#d-043) |
| §2.7 | [D-024](#d-024), [D-044](#d-044), [D-048](#d-048) |
| §3.3.3 | [D-048](#d-048) |
| §3.5 | [D-048](#d-048), [D-051](#d-051) |
| §4.3 | [D-009](#d-009), [D-012](#d-012), [D-049](#d-049) |
| §4.4 | [D-034](#d-034) |
| §4.4.2 | [D-011](#d-011), [D-019](#d-019), [D-021](#d-021), [D-023](#d-023), [D-038](#d-038) |
| §4.4.3 | [D-012](#d-012), [D-024](#d-024), [D-049](#d-049) |
| §4.4.4 | [D-008](#d-008), [D-026](#d-026), [D-033](#d-033), [D-035](#d-035), [D-039](#d-039), [D-041](#d-041), [D-043](#d-043), [D-044](#d-044), [D-045](#d-045), [D-046](#d-046), [D-059](#d-059), [D-060](#d-060), [D-061](#d-061) |
| §4.5 | [D-011](#d-011) |
| §4.5.1 | [D-007](#d-007) |
| §4.5.2 | [D-007](#d-007) |
| §4.6 | [D-002](#d-002), [D-028](#d-028), [D-029](#d-029), [D-030](#d-030), [D-031](#d-031) |
| §4.6.2 | [D-005](#d-005), [D-009](#d-009), [D-016](#d-016), [D-020](#d-020) |
| §4.7 | [D-038](#d-038), [D-042](#d-042) |
| §4.7.1 | [D-003](#d-003), [D-022](#d-022) |
| §4.7.2 | [D-006](#d-006) |
| §4.8 | [D-013](#d-013), [D-015](#d-015), [D-028](#d-028), [D-055](#d-055), [D-056](#d-056) |
| §4.10.1 | [D-015](#d-015), [D-047](#d-047) |
| §4.10.2 | [D-052](#d-052), [D-053](#d-053), [D-054](#d-054), [D-057](#d-057), [D-058](#d-058) |
| §5.3 | [D-021](#d-021), [D-023](#d-023), [D-042](#d-042), [D-052](#d-052), [D-053](#d-053), [D-054](#d-054), [D-057](#d-057), [D-058](#d-058) |
| Ch. 5 | [D-053](#d-053) |
| Fig. 4.1 | [D-001](#d-001), [D-007](#d-007), [D-017](#d-017), [D-025](#d-025) |
| Listing 4.1 | [D-003](#d-003), [D-004](#d-004), [D-006](#d-006), [D-021](#d-021), [D-032](#d-032), [D-036](#d-036) |
| Listing 4.2 | [D-003](#d-003), [D-004](#d-004), [D-019](#d-019), [D-021](#d-021), [D-022](#d-022), [D-044](#d-044), [D-045](#d-045), [D-046](#d-046), [D-048](#d-048) |
| Phase 2 | [D-002](#d-002) |
| none cited | [D-014](#d-014) |

## Open gaps

| Row | Kind | Tracked in |
|---|---|---|
| [D-007](#d-007) | Gap | #36, #34 |
| [D-009](#d-009) | Gap / Refines | #38 |
| [D-011](#d-011) | Gap | #35 |
| [D-039](#d-039) | Gap | #176, #31 |
| [D-054](#d-054) | Gap | #64 |

## Rows in force

### D-001

| | |
|---|---|
| Qualification | Fig. 4.1 (p. 29) draws Ingestion, Refinement, Governance Orchestrator, Transformation Engine, API Catalog and Web UI as separate containers; the text fixes no process topology. |
| What holds | **Concretizes.** Three processes from one image, split by plane: `api` (ingestion and refinement; produces to Kafka, never consumes), `orchestrator` (governance orchestrator and transformation engine; consumes only, serves no API, exposes only a Prometheus port), `catalog` (API catalog and standards publication; no Kafka at all, never writes data). |
| Corrected by | [D-025](#d-025): "consumes only": the orchestrator also publishes `data_product.recalculated` |
| Impact | Ch. 4 needs a deployment view mapping Fig. 4.1's containers onto the three planes, with the argument for splitting by plane rather than by entity. |
| Logged | 2026-12-06, M0 baseline (#3) |

### D-002

| | |
|---|---|
| Qualification | §4.6 (p. 24) and Phase 2 (p. 31) leave the broker open (Kafka or RabbitMQ); the event is called `base_data_updated`. |
| What holds | **Concretizes.** Apache Kafka 3.8 in KRaft mode. Topics `base_data.updated` and `data_product.recalculated` with 3 partitions; messages keyed by entity id; idempotent producer with `acks=all`; consumer group with manual offset commit. |
| Cited by later rows | [D-025](#d-025) |
| Impact | §4.6 can name Kafka with these reasons and use the dotted topic names. |
| Logged | 2026-12-06, M0 baseline (#3) |

### D-003

| | |
|---|---|
| Qualification | Listing 4.1 embeds the version in the id (`base_industrial_production_v1`); Listing 4.2 uses a calendar version (`2026.03.A`); lineage entries are `{base_id, timestamp_used}`; §4.7.1 proposes hybrid versioning (timestamps plus snapshots). |
| What holds | **Refines.** A stable logical id plus a monotonic integer `version`, unique per `(id, version)`. Every change INSERTs a row; rows are never updated. Lineage entries are `{base_data_id, version, timestamp_used}`. Only the event-sourced half of the hybrid model exists; there are no snapshots. |
| Impact | Rewrite Listings 4.1–4.2 in id + version form; §4.7.1 presents snapshots as a deferred optimization. |
| Logged | 2026-12-06, M0 baseline (#3) |

### D-004

| | |
|---|---|
| Qualification | Listing 4.1 puts `update_frequency` and `quality_status` under governance; Listing 4.2 has a `business_logic` block `{rule_id, rule_version, last_rule_update}` and `operational.status`. |
| What holds | **Contradicts the listings.** Freshness and quality are `operational` for both kinds (`update_frequency`, `last_refresh`, `data_quality_score`, `quality_status`). `business.domain` is mandatory for Base Data too. `rule_id` and `rule_version` are top-level product fields; `last_rule_update` is absent; `operational.status` is never set (an unused `ProductStatus` enum exists, #28). Products also carry technical metadata. Every block rejects unknown keys (`extra="forbid"`). |
| Cited by later rows | [D-032](#d-032) |
| Impact | Align Listings 4.1–4.2 with §2.4; decide `status` and `last_rule_update` in #28. |
| Logged | 2026-12-06, M0 baseline (#3) |

### D-005

| | |
|---|---|
| Qualification | §4.6.2 describes the trigger only as a step of the flow; the lineage records what was consumed. |
| What holds | **Extends.** Every product version records `triggered_by` and `triggered_by_version`, the Base Data update that started the run, published as `prov:wasStartedBy`. The SQL view `v_control_plane_timeline` derives event-to-product latency from it. |
| Impact | New point for §4.4.2 and §4.6: reactive provenance as a contribution. |
| Logged | 2026-12-06, M0 baseline (#3) |

### D-006

| | |
|---|---|
| Qualification | Listing 4.1: `storage_format: parquet`, `compression: snappy`; §4.7.2 treats Base Data as tables with standardized columns; the case study uses real SEADE data. |
| What holds | **Concretizes (simplification).** Each Base Data version is one numeric observation (`value`, `reference_period`) in a Postgres row with JSONB metadata; `storage_format` records the source format (csv, txt, json). Sources are mocks: local CSV and TXT files and a canned API response. |
| Impact | The case-study chapter must state that inputs are scalar observations, and mock data until M3. |
| Logged | 2026-12-06, M0 baseline (#3) |

### D-007

| | |
|---|---|
| Qualification | §4.5.1: an immutable copy of the raw data as received; §4.5.2: a separate refinement step; Fig. 4.1: a Raw Data Lake, and a Refinement Service that publishes the event. |
| What holds | **Gap.** No raw zone: `raw_data_pointer` points at the source file inside the image or at a mock URL. Connectors capture and normalize in one step, and the ingestion service publishes the event. |
| Cited by later rows | [D-038](#d-038) |
| Impact | Until #36, the text cannot claim lineage down to the original bytes or reprocessing without re-extraction. |
| Logged | 2026-12-06, M0 baseline (#3) |

### D-008

| | |
|---|---|
| Qualification | §4.4.4: JSON Schema validation against a central schema registry (e.g. a Kafka Schema Registry) before persisting or publishing. |
| What holds | **Concretizes (partially).** Pydantic v2 models (`extra="forbid"`, `composition_lineage` with `min_length=1`, bounded scores, enums) validate every record in-process before it is persisted and before its event is published. No exported JSON Schema and no registry yet. |
| Superseded in part by | [D-026](#d-026): "No exported JSON Schema and no registry yet" |
| Impact | §4.4.4 should describe code-first models exported as JSON Schema (after #25), with the registry decision from the M2 ADR. |
| Logged | 2026-12-06, M0 baseline (#3) |

### D-009

| | |
|---|---|
| Qualification | §4.3: products may consume other products; §4.6.2: the orchestrator finds the products that contain the updated resource "in their lineage". |
| What holds | **Gap / Refines.** Product definitions subscribe to Base Data ids only, matched with a JSONB containment query on the *definition* (prospective), not on past lineage (retrospective). `data_product.recalculated` is published but nothing consumes it, so products cannot feed products yet. |
| Impact | §4.6.2 should say "dependency declared in the product definition"; §4.3 remains unproven until #38. |
| Logged | 2026-12-06, M0 baseline (#3) |

### D-011

| | |
|---|---|
| Qualification | §4.4.2: `data_quality_score` fulfils DQ and consumers only access products above a threshold; §4.5: ingestion acts as a quality filter. |
| What holds | **Gap.** Scores are constants (99.0 for Base Data, 98.5 for products) and `quality_status` is always `validated`; no threshold is enforced. The only quality behavior is skipping a product whose dependencies are missing (no silent zeros), counted in a metric. |
| Impact | DQ cannot be claimed as met until #35. |
| Logged | 2026-12-06, M0 baseline (#3) |

### D-012

| | |
|---|---|
| Qualification | §4.4.3: write permissions for producers vs read permissions for consumers; API gateways route by governance metadata; the GDP is readable without access to its sensitive inputs. §4.3: composed products inherit governance policies. |
| What holds | **Concretizes (partially).** The HTTP APIs have no authentication yet. Enforcement exists at the SQL consumption port: governance-filtered views plus a least-privilege `bi_reader` role that cannot read the raw tables, so restricted assets are invisible to BI tools. Product sensitivity is declared by the product definition (GDP `internal`), independently of its inputs (services revenue `restricted`). |
| Corrected by | [D-024](#d-024): two views did not hold its claim, `v_lineage_edges` and `v_control_plane_timeline` |
| Impact | §4.4.3 can cite database-level enforcement. The text must reconcile §4.3 (inheritance) with §4.4.3 (indicator readable without its inputs). |
| Logged | 2026-12-06, M0 baseline (#3) |

### D-013

| | |
|---|---|
| Qualification | §1.2 and §2.5: DCAT 3 plus a Dublin Core extension (Silva et al., 2024) with completeness, validity and usage restrictions; §4.8: Swagger/OpenAPI as the discovery contract. |
| What holds | **Extends / Gap.** Both HTTP planes serve OpenAPI. The catalog projects the same records onto DCAT 3 (`Catalog`, `DatasetSeries`, `Dataset`), Dublin Core terms, schema.org `Dataset`, W3C PROV-O (prospective `prov:Plan` vs retrospective `prov:Activity`, with a ProvONE profile), DQV quality measurements, ODRL access policies and OpenLineage (posted to Marquez). `?profile=jsonld` adds only `@context`, `@id` and `@type`. Operational terms with no standard home are minted under `edp:`. The Silva et al. extension is not implemented. All of it lives in `adapters/standards/`; `domain/` was not changed. |
| Gap closed by | [D-027](#d-027): the Silva et al. extension, recorded as not implemented, is implemented |
| Cited by later rows | [D-028](#d-028), [D-034](#d-034) |
| Impact | Strengthens IN beyond the qualification. §2.5 and §4.8 should present "standards at the boundary". The DC extension is evaluated in the M2 ADR (#23). |
| Logged | 2026-12-06, M0 baseline (#3) |

### D-014

| | |
|---|---|
| Qualification | Not addressed. |
| What holds | **Extends.** Run identifiers are derived, never random: a run URI is a pure function of `(entity_id, version)`, and its OpenLineage `runId` is that URI's UUIDv5. One execution therefore has the same identity in PROV-O and in OpenLineage, and re-emitting lineage is idempotent. |
| Impact | New point for §4.4 (traceability across standards). |
| Logged | 2026-12-06, M0 baseline (#3) |

### D-015

| | |
|---|---|
| Qualification | §1.3: lifecycle events (schema evolution, access patterns) as first-class metadata; §4.10.1: event-to-product latency; §4.8: a web UI. |
| What holds | **Concretizes (partially).** Prometheus metrics, including `datamesh_control_plane_latency_seconds` (event-to-product latency) and consume lag; a provisioned Grafana dashboard; Marquez for the lineage graph; Metabase over the governed views. Access patterns are not recorded, and there is no web UI. |
| Impact | §4.10.1 can name the metric; the UI stays future work until #42. |
| Logged | 2026-12-06, M0 baseline (#3) |

### D-016

| | |
|---|---|
| Qualification | §4.6.2: a failed update returns to the queue, so a product is never orphaned from an update. |
| What holds | **Concretizes (with defects).** At-least-once consumption with a manual offset commit after processing; the write path is ordered commit → Kafka → OpenLineage, with lineage fail-open. Defects: a failed message is skipped when a later one commits (#13); publish-after-commit is not transactional, so a crash between the two loses the event (outbox, #48); a redelivery after the DB commit mints a duplicate product version (#49). |
| Superseded in part by | [D-020](#d-020): the first defect, a failed message skipped when a later one commits (#13) |
| Impact | The guarantee stated in §4.6.2 holds only after #13, #48 and #49. |
| Logged | 2026-12-06, M0 baseline (#3) |

### D-017

| | |
|---|---|
| Qualification | §2.6: the orchestrator validates metadata compliance at ingestion; Fig. 4.1: the Governance Orchestrator enforces update policies. |
| What holds | **Refines.** Validation runs where a record is created: in the ingestion service for Base Data, in the recalculation service for products. The orchestrator's own policy is the dependency check (skip a product with incomplete inputs). |
| Impact | Reword §2.6 and the Fig. 4.1 caption: governance is enforced at every write, not by one component. |
| Logged | 2026-12-06, M0 baseline (#3) |

### D-019

| | |
|---|---|
| Qualification | Listing 4.2 (p. 22) records `business_logic {rule_id, rule_version, last_rule_update}`; §4.4.2 (p. 22): versioning the computational rule "establishes strict reproducibility". The text does not say how a recorded version is bound to the code that ran. |
| What holds | **Refines.** Rules are registered and resolved by `(rule_id, rule_version)`. A registered version is immutable (re-registering it raises), so the `rule_version` in product metadata, and the `prov:Plan` it is published as, names exactly one formula. Versions of one rule coexist, so an old product version stays re-computable with the rule it recorded. A definition naming an unregistered version stops the API at startup and fails the recalculation; it never falls back to another version. |
| Impact | §4.4.2 can state the mechanism: the registry enforces version identity, and a formula change requires a new version. |
| Logged | 2026-12-06, M1, PR #75 (#14) |

### D-020

| | |
|---|---|
| Qualification | §4.6.2 (p. 25): should a technical failure occur during a product update, the event "returns to the queue to be executed again", so a product is never orphaned from an update of its source. |
| What holds | **Refines** (supersedes the first defect of D-016; #48 and #49 stand). Kafka has no per-message requeue, so "returns to the queue" is built from offsets. A failed event is retried in place: the consumer seeks its partition back to the failed offset and reads it again after a bounded pause (`ORCHESTRATOR_RETRY_PAUSE_SECONDS`, constant until M5). An offset is committed only for the record just processed. Events behind it on its partition (the same entity) wait, so per-entity order holds. An event that always fails blocks its partition until the M5 dead-letter policy (#49). |
| Impact | §4.6.2 should describe redelivery as offset rewind with ordered, in-place retry, name head-of-line blocking as the trade-off, and point at the DLQ for poison events. The integration tests and the stop-Postgres check in PR #78 are evidence for the fault-tolerance claim (RQ evaluation, §5.3). |
| Logged | 2026-12-06, M1, PR #78 (#13) |

### D-021

| | |
|---|---|
| Qualification | Listing 4.1 (p. 21) gives Base Data a `provenance.reference_period` in free form; Listing 4.2 (pp. 21–22) gives the product none; §4.4.2 (p. 22) and §5.3 (p. 33) require a retroactive correction to propagate through the lineage. How inputs align in time is not stated. |
| What holds | **Concretizes** (supersedes D-010; implements D-018 for Base Data and the recalculation rule). `reference_period` is validated as `YYYY-MM` wherever it appears. Base Data is identified by `(base_data_id, reference_period, version)`, with `version` counting revisions of one period; its URIs, run identifiers and OpenLineage dataset versions include the period (`/base-data/{id}/periods/{P}/versions/{v}`). A `base_data.updated` for P recomputes P only, from each dependency's latest version for P, and skips the product when one has none. Lineage entries, product metadata and `data_product.recalculated` carry the period, and a model validator rejects a product or event whose inputs refer to another period. A Base Data asset's "latest" is the latest revision of the latest period, not the latest write. Product versions still count across periods, each recording its period, until part 2. |
| Superseded in part by | [D-022](#d-022): the interim product numbering, versions counted across periods |
| Impact | As D-018. In addition, §4.4.2 can state that alignment is enforced by validation, and Listing 4.1 fixes the format of `reference_period`. |
| Logged | 2026-12-07, M2, PR #92 (#37, part 1 of 3) |

### D-022

| | |
|---|---|
| Qualification | As D-018: Listing 4.2 (pp. 21–22) identifies a product by `product_id` and a calendar version, with no period; §4.7.1 (p. 26) describes version histories without saying what a version counts. |
| What holds | **Concretizes** (supersedes D-018, now implemented in full, and the interim product numbering of D-021). Products are identified by `(product_id, reference_period, version)`, with `version` counting the revisions of one period, exactly as Base Data. Product URIs and run identifiers include the period (`/data-products/{id}/periods/{P}/versions/{v}`). DCAT 3 follows the key at three levels: the asset is a `dcat:DatasetSeries` whose members are its periods (`dcat:first`, `dcat:last`); a period is a `dcat:Dataset` with `dct:temporal` whose revisions are its versions (`dcat:hasVersion`, `dcat:hasCurrentVersion`); a revision is a `dcat:Dataset` that `dct:isVersionOf` its period, with `dcat:previousVersion` inside the period. The catalog serves `/periods/{P}` as the current value of a period. |
| Cited by later rows | [D-042](#d-042) |
| Impact | §4.7.1 describes version histories per period, for products as for Base Data. Listing 4.2's identifier becomes `(product_id, reference_period, version)`. Ch. 4's standards section can present the three DCAT levels. |
| Logged | 2026-12-07, M2, PR #93 (#37, part 2 of 2) |

### D-023

| | |
|---|---|
| Qualification | §5.3 (p. 33) validates the system under a retroactive correction of a Base Data source: does GDP react, recalculate and update its governance metadata without human intervention? §4.4.2 (p. 22): the correction is detected through the lineage. No acceptance criteria are given. |
| What holds | **Concretizes.** One end-to-end scenario over the Compose stack (`tests/e2e/test_gdp_propagation.py`), in order: January's two inputs give GDP for January; February industrial production with no February services gives no February GDP, the skip is counted (`datamesh_recalculations_skipped_total`) and January is untouched; a revised January industrial figure gives January its next revision with no manual step. The criteria: the new revision's lineage pins the revised input and the unchanged services version; its lineage differs from the previous revision's in exactly the industrial entry (the services entry is identical, `timestamp_used` included); its trigger is the revision; the superseded revision is still served unchanged. |
| Impact | §5.3's system validation can state these criteria as the pass condition and cite the test. "Governance metadata" is covered by the lineage and the trigger; the operational fields (`last_refresh`, quality) are not asserted until #35 and #64. |
| Logged | 2026-12-07, M2, PR #94 (#63) |

### D-024

| | |
|---|---|
| Qualification | §4.4.3 (pp. 22–23): consumption permissions are separate from write permissions, and a consolidated indicator (GDP) is readable without permission on its sensitive inputs. §2.7: requirement SE (share consolidated indicators without exposing sensitive raw inputs) and TR (traceability through lineage). |
| What holds | **Refines** D-012, and corrects it: two views did not hold its claim. `v_lineage_edges` joined every input's value whatever the input's sensitivity, and `v_control_plane_timeline` had no sensitivity filter. Governance at the consumption port now applies to each asset by its own `sensitivity_level`, not only to the asset a row is about. A restricted product has no row in any view. A restricted Base Data value appears in no view: as an input of a visible product it keeps its lineage edge (id, period, version, `timestamp_used`), with the value withheld and its label shown (`base_data_sensitivity_level`). An integration test reads every granted view as `bi_reader` and fails on any restricted value or restricted product (`tests/integration/test_consumption_port.py`). |
| Impact | §4.4.3 can state the rule precisely: data access follows each asset's own sensitivity, and a restricted input stays visible as lineage metadata. It also offers the reconciliation of §4.3 (inheritance) with §4.4.3 that D-012 left open: a product inherits its inputs' labels, carried on its lineage, not their restriction. The governance part of the evaluation can cite the test as its pass condition. |
| Logged | 2026-12-07, M2, PR #118 (#115) |

### D-025

| | |
|---|---|
| Qualification | As D-001: Fig. 4.1 (p. 29) draws the Governance Orchestrator between the Message Broker and storage; the text fixes no process topology. |
| What holds | **Concretizes** D-001, and corrects it: D-001 says the orchestrator "consumes only", but after committing a recalculation it publishes `data_product.recalculated` (D-002's second topic), keyed by product id. What the plane split forbids is narrower, and is now checked on the import graph by `tests/unit/test_architecture.py`: the api reaches no Kafka consumer, the orchestrator reaches no web framework (its one port is the metrics endpoint), the catalog reaches no Kafka code, and no process imports another. The same tests check ADR 0001's layering: each layer imports only the layers it may, and `domain/` only pydantic and the standard library. |
| Impact | Ch. 4's deployment view shows the orchestrator consuming `base_data.updated` and producing `data_product.recalculated`. The structural claims (a domain that knows no standard, three separate planes) can cite the tests as their check, as an architecture fitness function. |
| Logged | 2026-12-07, M2, PR #127 (#110) |

### D-026

| | |
|---|---|
| Qualification | §4.4.4 (p. 23): metadata is validated by JSON Schema against "a central schema registry (the orchestrator engine or e.g. a Kafka Schema Registry)" before it is persisted or published. |
| What holds | **Concretizes** D-008's open question. No registry service runs. The Pydantic models remain the validators in the process that writes. They are exported as JSON Schema 2020-12 into `docs/schemas/`, one directory per version, immutable once published, each with a resolvable `$id`. Evolution is backward compatible within a major version (only optional properties are added), and CI checks the export (#25). A registry is warranted when a producer outside this repository publishes to the control plane. |
| Superseded in part by | [D-033](#d-033): "Evolution is backward compatible within a major version (only optional properties are added)", and the premise that one image runs every consumer |
| Cited by later rows | [D-041](#d-041) |
| Impact | §4.4.4 can name the qualification's first option, the platform as the registry, with the schemas versioned and checked in CI. It should state the condition under which a Kafka Schema Registry would be added. |
| Logged | 2026-12-07, M2 decision: ADR 0004, PR #135 (#23; implementation #25) |

### D-027

| | |
|---|---|
| Qualification | §1.3 (contribution 2) and §2.5 (p. 7): an evaluated Dublin Core extension with descriptors for completeness, validity and usage restrictions, following Silva et al. (2024), "to support public statistical credibility". The References list the paper as by "Hudson A. B. da Silva, Kelly Rosa Braghetto, and Pedro Henrique Dias Valle", SBBD 2024, "pp. 271–283". |
| What holds | **Concretizes**, and corrects a citation. As D-013, which recorded the extension as not implemented. The extension is a Dublin Core application profile of three descriptors, each on an existing DCMI or W3C term, and published as a DCMI Tabular Application Profile. **Completeness** is a DQV measurement in `ldqd:completeness`, computed from lineage and the definition. **Validity** is `dct:valid`, the interval from a version's refresh to one update period later; a product's ends with its earliest-ending input's. **Usage restrictions** are `dct:accessRights` and the ODRL policy. The producer declares the update frequency (#133). The paper (SBBD 2024, short paper, pp. 876–882, doi:10.5753/sbbd.2024.243162) is by H. A. B. da Silva, J. V. dos Santos, J. E. M. Jochem, A. Fleck, R. dos S. Mello, C. F. Dorneles and R. Fileto (UFSC). It proposes 31 elements for the Céos project, which analyses public procurement to fight corruption, publishes them only as a figure, and leaves their evaluation open. |
| Superseded in part by | [D-037](#d-037): what the descriptors are: a DCAT 3 profile, not a Dublin Core extension or application profile |
| Impact | Correct the bibliography entry (authors, pages, DOI). §2.5: "validity" is currency against the update periodicity, as in the paper. §1.3: the evaluated extension is the three-descriptor profile; the paper's other 26 elements are out of scope, and six of them are already published as DCMI or DCAT terms. The "public statistical credibility" framing is the dissertation's, not the paper's. |
| Logged | 2026-12-07, M2 decision: ADR 0004, PR #135 (#23; implementation #133, #134) |

### D-028

| | |
|---|---|
| Qualification | §1.2 and §4.8 (pp. 27–28): products are formalized as contracts through API catalogs (Swagger/OpenAPI). §4.6 (p. 24): the event carries the updated resource's id and the new version's timestamp. No statistical exchange standard and no event envelope are named. |
| What holds | **Extends** D-013. The control-plane messages become CloudEvents 1.0.2 in the Kafka binding's structured mode, each with an id derived from the version's key and a thin payload (#24). Each product definition is published as a Bitol ODPS document whose ports reference ODCS contracts (#26). Each indicator is published as a W3C RDF Data Cube dataset with SDMX concepts (#27). SDMX-ML and SDMX-JSON messages, DDI and a runtime schema registry are not adopted (ADR 0004). |
| Cited by later rows | [D-030](#d-030), [D-042](#d-042), [D-055](#d-055), [D-056](#d-056) |
| Impact | §4.8: OpenAPI is the API contract, and ODPS with ODCS the data contract that maps dependencies between products. §4.6 names CloudEvents as the envelope. The Ch. 4 standards section can use ADR 0004's table of concerns. |
| Logged | 2026-12-07, M2 decision: ADR 0004, PR #135 (#23; implementation #24, #26, #27) |

### D-029

| | |
|---|---|
| Qualification | §4.6 (p. 24): the event carries "the updated resource ID and the timestamp of the new version"; the producer does not know its dependents. |
| What holds | **Concretizes**, and corrects the baseline. `base_data.updated` carried the value and the source system, and `data_product.recalculated` the value, the trigger and the whole composition lineage. Both now carry only the version's key (`id`, `reference_period`, `version`) and `occurred_at`. The ingestion API answers with that event. The orchestrator keeps what it computed (value, lineage, trigger) in process, for its log and its OpenLineage run, and never publishes it. The contract rejects an event with the old fields, so a deployment holding older events resets (`DEPLOYMENT.md`). |
| Cited by later rows | [D-030](#d-030) |
| Impact | §4.6 can state the payload exactly, a version's key and its timestamp, and the reason: the record is the single source, and the event says only that it exists. |
| Logged | 2026-12-07, M2, PR #136 (#24, part 1 of 2) |

### D-030

| | |
|---|---|
| Qualification | §4.6 (pp. 24–26): an event on a broker carries the updated resource's id and the new version's timestamp. No envelope or event format is named. |
| What holds | **Concretizes** D-028. Both messages are CloudEvents 1.0.2 in the Kafka binding's structured mode (`application/cloudevents+json`). The attributes: `id` is the event's URI derived from the version's key, the same URI PROV-O names as the trigger a recalculation `prov:wasStartedBy`; `source` is the writing service's agent URI; `type` is the domain type under the reverse-DNS prefix `org.w3id.edp`, from the `edp:` namespace; `subject` is the URI of the version announced, which the catalog serves; `time` is when it was written; `partitionkey` is the entity id, which is also the Kafka key; `data` is the version's key (D-029). The envelope lives in `adapters/standards/`, and `domain/` did not change for it. The orchestrator rejects any other message, an event from before the envelope included, so a deployment holding older events resets. |
| Superseded in part by | [D-034](#d-034): the CloudEvents `type` prefix `org.w3id.edp` |
| Impact | §4.6 can name the envelope and its attributes, and §4.4 (traceability across standards) can extend D-014: the event that started a run has one URI, in the message, in the provenance and in the catalog. |
| Logged | 2026-12-08, M2, PR #137 (#24, part 2 of 2) |

### D-031

| | |
|---|---|
| Qualification | §4.6 (pp. 24–26): a broker (Kafka, RabbitMQ, SNS/SQS) carries the events; the producer does not know its dependents. Topics, partitions and replication are not discussed, and neither is how topics come to exist. |
| What holds | **Concretizes** §4.6. The topology is declared in code, not left to the broker: `base_data.updated` and `data_product.recalculated`, 3 partitions each, replication factor 1 on the single development broker. The api and the orchestrator apply it at startup; the broker's auto-creation is off, and a topic unlike its declaration stops the process instead of being altered. An integration test proves per-entity ordering across the partitions through the real ingestion path. |
| Impact | §4.6 can state the topology as part of the architecture: topics per event type, keyed by entity id, a partition count that bounds the control plane's parallelism, and a declared, not implicit, creation. |
| Logged | 2026-12-09, M2, #142 |

### D-032

| | |
|---|---|
| Qualification | Listing 4.1 (pp. 20–21): the producer declares `update_frequency`, under governance (D-004 moved it to operational, as §2.4 defines freshness). |
| What holds | **Refines** D-004. The producer declares the frequency in the ingestion payload, and the service copies it into the version's `operational.update_frequency`; before, nobody could, and every version was `on_demand`. The value is from a closed set: `on_demand`, `continuous`, `daily`, `weekly`, `monthly`, `quarterly`, `annual`, `irregular`. Each set member except `on_demand` is a concept of the EU Frequency authority table, which DCAT publishes as `dct:accrualPeriodicity`. A value outside the set is a `422` at ingestion, not a term minted on publication. The case study's three sources declare `monthly`. Products stay `on_demand`: they change when an input does. |
| Superseded in part by | [D-036](#d-036): "each set member except `on_demand` is a concept of the EU Frequency authority table" |
| Impact | Listing 4.1 can keep `update_frequency` as the producer's declaration, but under the operational dimension, with its values named as a closed set mapped onto the EU Frequency table. |
| Logged | 2026-12-09, M2, #133 |

### D-033

| | |
|---|---|
| Qualification | §4.4.4 (p. 23): metadata is validated by JSON Schema against a central schema registry before it is persisted or published. The text says nothing about how a schema evolves, which reader a change breaks, or how a message names its schema. |
| What holds | **Refines** D-026, and supersedes its "no forward compatibility". Two kinds of reader. A closed reader rejects any member its schema does not declare: the ingestion plane reading payloads, and every write the platform makes. An open reader is used wherever one plane reads what another wrote, or anything outside the image reads the platform's output: it ignores unknown members, validates known ones strictly, and refuses an unknown major version. Each schema is versioned on its own (SemVer), never changed once published, and identified by a resolvable `$id`. Every CloudEvent names the schema of its `data` in `dataschema`. The rules are in `SPEC.md`. |
| Cited by later rows | [D-035](#d-035), [D-041](#d-041) |
| Impact | §4.4.4 should state the asymmetry and why: which side changes first decides which changes break. It should also say that each event names the exact schema of its data, which the auditability argument can cite. |
| Logged | 2026-12-09, M2 decision: ADR 0005 (#25) |

### D-034

| | |
|---|---|
| Qualification | §2.5 and §4.4: the model rests on DCAT 3 and its extensions; the text names no namespace for terms the platform defines, and no identifier for the artifact. |
| What holds | **Concretizes** D-013 and **supersedes** D-030's type prefix. The terms the platform mints (`edp:`, D-013) live in `https://w3id.org/event-driven-data-product-architecture/vocab#`. That is a permanent identifier named after the dissertation and the repository, which the maintainer registers at w3id.org. It redirects to GitHub Pages deployed from this repository. The CloudEvents `type` prefix is derived from it, `org.w3id.event-driven-data-product-architecture.`, in place of D-030's `org.w3id.edp`. The two event schemas whose description names the type are republished at 1.0.1. All of it lands before the first release, so no release publishes the placeholder `https://w3id.org/edp#`. |
| Impact | §2.5 and §4.4 (IN) can cite the namespace, and say that what it resolves to is checked against the code that mints it. The dissertation cites the namespace, not the placeholder. |
| Logged | 2026-12-10, M2 decision: ADR 0006 (#155) |

### D-035

| | |
|---|---|
| Qualification | §4.4.4 (p. 23): metadata is validated against its schema before it is persisted or published. The text treats validation as a property of the write path. |
| What holds | **Refines** §4.4.4 and D-033, as a finding: **validation at write time is insufficient if any read path bypasses the model.** Every write was validated by the closed models. Yet the catalog's native payloads and history rows served the stored JSON without reading it through any model, until #151. The SQL consumption views served to `bi_reader` read it by path, outside Python, so a member renamed in the model would read as `NULL` in a view that filters on it. The remedy is a check, not a one-off fix: Python reads stored metadata only through the open reader, and every path a view reads must be a member of the model stored in that table (`tests/unit/test_read_paths.py`). |
| Cited by later rows | [D-038](#d-038) |
| Impact | §4.4.4 should say that validation binds every read path to the model, not only the write path, and how the implementation checks it. The evaluation (#152, the architectural review against DQ and GV) reports this as a finding. |
| Logged | 2026-12-10, M2, #156 (a finding of #151) |

### D-036

| | |
|---|---|
| Qualification | Listing 4.1 (pp. 20–21): the producer declares `update_frequency`. |
| What holds | **Supersedes** D-032's "each set member except `on_demand` is a concept of the EU Frequency authority table". `on_demand` is the table's `AS_NEEDED` ("as needed": "Item is updated as deemed necessary"), so every frequency the platform publishes is an authority's concept, and `edp:onDemand` is gone from the code and from the vocabulary. D-032 had claimed the table had no equivalent, which was wrong: the review checked the table's concepts one by one. |
| Impact | Listing 4.1's closed set maps entirely onto the EU Frequency table, with no value of the platform's own. |
| Logged | 2026-12-10, M2, #134 (its review of ADR 0004, decision 6) |

### D-037

| | |
|---|---|
| Qualification | §1.3 (contribution 2) and §2.5 (p. 7): an evaluated "Dublin Core extension" with descriptors for completeness, validity and usage restrictions, following Silva et al. (2024). |
| What holds | **Refines** D-027. The three descriptors are a **DCAT 3 profile**, which DCAT 3 §4 defines as "a specification for a data catalog that adds additional constraints to DCAT". They are not an extension: the profile mints no property and no class. Its one minted individual is the metric that the completeness measurement names (`edp:completenessMetric`, a `dqv:Metric` in `ldqd:completeness`), because DQV leaves metrics to their publishers. Every Dublin Core property is a DCMI Metadata Term (`http://purl.org/dc/terms/`), never one of the fifteen-element namespace. The profile does not claim to be a Dublin Core Application Profile in the Singapore Framework's sense, whose mandatory Description Set Profile rests on the DCMI Abstract Model. It is documented by that framework's five components, and its constraints are in DCTAP, a DCMI Community Specification since 2023. Two of D-027's details change. Validity keeps an interval with a missing end when the frequency has no period (`AS_NEEDED`, `CONT`, `IRREG`), as DCMI allows, so `dct:valid` is mandatory. The policy's declared name moves from `edp:accessControl` to `dct:identifier`. |
| Impact | §1.3: contribution 2 is "a DCAT 3 profile of three descriptors on DCMI Metadata Terms, DQV and ODRL", not "a Dublin Core extension". The text should say why an extension would duplicate existing terms, and that DCAT 3 says its profiles are what the Dublin Core community calls application profiles. Where §1.3 and §2.5 say "Dublin Core", they mean DCMI Metadata Terms. |
| Logged | 2026-12-10, M2 decision: ADR 0007 (#134) |

### D-038

| | |
|---|---|
| Qualification | §4.7 (p. 26–27) proposes hybrid versioning aimed at re-runability, "why did indicator X have value Y on date Z", and §4.4.2 (p. 22) treats immutable versions with composition lineage as what makes a product traceable. |
| What holds | **Refines** §4.7 and §4.4.2, as a finding (F-001, [`FINDINGS.md`](FINDINGS.md)): **an append-only data model does not by itself produce an auditable one.** Four times a record's meaning depended on mutable state outside its version chain: the latest input whatever its period (D-010), read paths that bypassed the model (D-035), the product definition that completeness and the PROV plan read (ADR 0007, decision 6), and the raw-data pointer into the image (D-007). The first two are fixed, the third is guarded until #31, the fourth is open in #36. |
| Impact | §4.7 states the condition beside the hybrid versioning proposal. §4.4.2 names what lineage must pin besides input versions: the rule version, the definition and the raw bytes. The results chapter presents F-001 with its instances; §5.3 and the architectural review (#152) report them. |
| Logged | 2026-12-11, M2, PR #172 (#168) |

### D-039

| | |
|---|---|
| Qualification | §4.4.4 (p. 23): before any metadata record, "whether describing a Base Data update or a new Data Product rule", is persisted or published, it must pass strict validation; "if a domain attempts to register or update a data product with malformed metadata", the control plane rejects the request. |
| What holds | **Gap.** A product definition, the metadata the control plane executes (dependencies, rule id and version, business and governance blocks), is validated by no domain model and published in no schema. `api/seed.py` writes it through a persistence class (`DataProductDefinition`, `infrastructure/models.py`). The orchestrator reads its blocks with closed models, although another plane wrote them, and the catalog serves its dependencies through no model at all. `tests/unit/test_read_paths.py` scans only stored asset metadata, so it could not see either read. Nor does any interface exist through which a domain registers or updates a product or submits metadata: each connector builds its payload in this repository, with the metadata blocks written in code, so the closed ingestion boundary guards today against this repository's own code only. #176 validates definitions like every other record, before #31 makes them a producer's input. |
| Cited by later rows | [D-043](#d-043) |
| Impact | §4.4.4 must extend validation to product definitions (after #176) and say that no registration interface exists yet: the rejection it describes is enforced on the platform's own writers. §4.5 should say which inputs a domain supplies and which the case study writes in code. |
| Logged | 2026-12-12, M2, #173 (its gap report: G-01, G-08) |

### D-041

| | |
|---|---|
| Qualification | §4.4.4 (p. 23): the platform uses "JSON Schema as the formal validation mechanism", which checks mandatory blocks and "that constraints like timestamps adhere to the correct ISO formats". |
| What holds | **Refines** D-026 and D-033. The validator that runs is the Pydantic model, and the published JSON Schema, its export, promises less. Three rules hold in the model only: a product's lineage must be of its own period (a model validator, which JSON Schema 2020-12 cannot express); a timestamp must parse, while the schema's `format: date-time` is an annotation that a schema validator does not assert by default; and the models run in Pydantic's lax mode, which coerces values the schema types strictly. So each accepts documents the other rejects. The version classifier compares schemas, so a change to a validator alone needs no new version. ISO timestamps hold by construction, not by validation: the platform sets every timestamp, and the writing model serializes it as ISO 8601. What the schema promises against the validator, and how a validator change is versioned, is decided in #178. |
| Cited by later rows | [D-043](#d-043), [D-059](#d-059) |
| Impact | §4.4.4 should name the model as the validator and the schema as its published contract, list what the schema does not express and how a validator change is versioned (#178), and say that ISO timestamps are guaranteed by the writer, not checked on input. |
| Logged | 2026-12-12, M2, #173 (its gap report: G-03, G-11) |

### D-042

| | |
|---|---|
| Qualification | §4.7 (pp. 26–27): hybrid versioning keeps every version re-runnable, and §5.3 has a retroactive correction yield a new product version. D-028 publishes each indicator as an RDF Data Cube data set; neither text says how a revised period appears in it. |
| What holds | **Concretizes** D-028. The Data Cube publication shows one observation per reference period, valued by the period's current revision and linked to it with `prov:wasDerivedFrom`. Earlier revisions stay citable at DCAT's revision level (D-022), not in the cube. The SDMX-RDF terms `sdmx-dimension:refPeriod` and `sdmx-measure:obsValue` are used directly, with periods as `xsd:gYearMonth` literals, so no term is minted. The cube is a distribution of the product's DCAT series. No unit of measure is published until a product definition declares one (#176). |
| Impact | Ch. 4's standards section and §4.7 should say that the statistical view shows the series as it stands while DCAT carries its revisions. §5.3's evaluation can show a corrected period changing one observation and adding one DCAT revision. |
| Logged | 2026-12-12, M2 decision: ADR 0009 (#27) |

### D-043

| | |
|---|---|
| Qualification | §4.4.4 (p. 23): strict validation makes governance computational. Malformed metadata and "missing compliance tags" are rejected, with "JSON Schema as the formal validation mechanism". §2.6 (p. 8): the control plane automates policy enforcement and validates metadata compliance at ingestion. |
| What holds | **Refines** §4.4.4 and §2.6, as a finding (F-003, [`FINDINGS.md`](FINDINGS.md)): **governance made computational still drifted from the governance it claimed, in both directions.** The enforcement fell short of the claim three times: product definitions validated by no model (D-039), compliance tags required by nothing (D-040), and an ADR confirmation naming a test that did not exist (#187). The published contract fell short of the enforcement once: the JSON Schema, generated from the validating model, drops what JSON Schema cannot assert (D-041). |
| Impact | §4.4.4 says which governance claims are enforced and where, and names the model and its published contract separately. §2.6 states the condition: one source for a claim and its enforcement, or a check between them. The results chapter presents F-003. The architectural review (#152) reports it under GV. |
| Logged | 2026-12-12, M2, the maintainer's steer of 2026-12-12 on #173's gap report (#189) |

### D-044

| | |
|---|---|
| Qualification | §4.4.4 (p. 23): metadata with "missing compliance tags" is rejected. Listing 4.2 (p. 22): `"compliance_tags": ["LGPD_compliant"]`. §2.7 (p. 10), SE: "strict adherence to privacy laws (e.g., the Brazilian LGPD)", sharing "consolidated indicators without exposing the sensitive raw data that fueled them". |
| What holds | **Concretizes** what a compliance tag is, which the text leaves open, and **refines** Listing 4.2's example. A tag declares which law applies to a version, never that the law is met, so `LGPD_compliant` is retired. The member becomes `governance.applicable_laws`: a required, non-empty set of codes from a closed set. `lgpd` is published as `dpv:hasApplicableLaw` with the LGPD's LexML URN (`urn:lex:br:federal:lei:2018-08-14;13709`), and `not_applicable` as `dpv:hasApplicableLaw dpv:NotApplicable`, excluding any other code. The W3C Data Privacy Vocabulary 2.3, a Community Group report, supplies the relation and the "none" term but has no Brazilian law, so the platform coins only the scheme, `edp:applicableLaws`. Base Data declares its laws through its connector, a product through its definition; the platform does not check a product's laws against its inputs'. The record schemas go to 2.0.0 and records name their schema. D-040's gap stays open until #177 implements this. |
| Superseded in part by | [D-046](#d-046): that the change "refines Listing 4 |
| Superseded in part by | [D-048](#d-048): that "the platform does not check a product's laws against its inputs'" |
| Cited by later rows | [D-045](#d-045) |
| Impact | §4.4.4 states the rule: every version declares the laws that apply, from a published scheme, with "none" declared explicitly, and the write is rejected otherwise. Listing 4.2's example becomes `"applicable_laws": ["lgpd"]`. §2.4's governance dimension names DPV and LexML. §2.7's SE scenario says that GDP declares no applicable law while its services input declares the LGPD, by the definition's declaration, not by a check. |
| Logged | 2026-12-13, M2 decision: ADR 0010 (#177), under the maintainer's R9 and steer |

### D-045

| | |
|---|---|
| Qualification | §4.4.4 (p. 23): "if a domain attempts to register or update a data product with malformed metadata or missing compliance tags, the request is immediately rejected by the control plane". Listing 4.2 (p. 22): `governance.compliance_tags`. |
| What holds | **Concretizes** §4.4.4, as D-044 decided. **Supersedes D-040**: its gap is closed. Every Base Data and product version now carries `governance.applicable_laws`, required and non-empty, from a closed set (`lgpd`, `not_applicable`), each law once, `not_applicable` alone. A write without it, with an unknown law, or with `not_applicable` beside a law is rejected by the model, and a JSON Schema validator rejects the same documents against the published `IngestionPayload`, `BaseDataMetadata` and `DataProductMetadata` 2.0.0, since each rule is one JSON Schema can state. The catalog publishes each code as `dpv:hasApplicableLaw` with the LGPD's LexML URN or `dpv:NotApplicable`, in DCAT and in the annotated record. `docs/vocab.ttl` publishes the scheme `edp:applicableLaws`, generated from the same map, and `edp:complianceTag` is gone. DPV 2.3 and its locations are pinned for the term check. The services connector declares `lgpd`, the other connectors and the GDP definition `not_applicable`. |
| Cited by later rows | [D-046](#d-046) |
| Impact | §4.4.4 can now state the rejection as implemented, naming the member, the scheme and where each is enforced: the model at every write, and the published schema for readers outside the image. Listing 4.2's example becomes `"applicable_laws": ["lgpd"]`. |
| Logged | 2026-12-13, M2, #177 (ADR 0010, implemented) |

### D-046

| | |
|---|---|
| Qualification | Listing 4.2 (p. 22), the enriched metadata of a data product: `"compliance_tags": ["LGPD_compliant"]`. §4.4.4 (p. 23): a request with "missing compliance tags" is rejected by the control plane. |
| What holds | **Contradicts** Listing 4.2: **the implementation corrected the paper.** **Supersedes part of D-044**: that the change "refines Listing 4.2's example". The listing specifies a claim that no component of the architecture could check or ground: that a product complies with the LGPD. Implementing §4.4.4's rejection exposed it, because a validator has to know what a tag means before it can reject one, and "complies" has no test the platform could run. The member is therefore `applicable_laws`, which states that a law applies (ADR 0010, D-045), and no compliance is asserted anywhere. |
| Impact | Listing 4.2 shows `"applicable_laws"`, and its text says why the qualification's version was wrong rather than replacing it silently. The results chapter presents it as a contribution, beside D-018, where the same listing gave a product no reference period and so left §4.4.2's retroactive correction ill-defined: in both, implementing a requirement exposed an error in the design that was meant to meet it. |
| Logged | 2026-12-16, M2, the maintainer's review of ADR 0010 (#200) |

### D-047

| | |
|---|---|
| Qualification | §1.3 (p. 2), third contribution: "A practical assessment of replacing static batch workflows with active metadata-driven orchestrators to reduce latency and maintain consistency". §1.2 (p. 2): "Evaluate the shift from traditional batch pipelines to event-driven orchestration". §4.10.1 (p. 29) measures the event-to-product time and the breaking point, and names nothing to compare them with. |
| What holds | **Refines** §1.2 and §1.3: the performance experiments **characterize this system and compare it with nothing** ([`evaluation/`](evaluation/README.md)). No reduction in latency is claimed as a result. What is claimed is measured: how the system behaves at a stated load on a stated host, that a correction reaches the product with no schedule and nobody intervening (#64), and that no update is lost (#51). That a schedule of period T adds a wait of T/2 on average is given as arithmetic about schedules, apart from the results. |
| Superseded in part by | [D-050](#d-050): the standing of the arithmetic about schedules, which becomes a claim of the dissertation |
| Impact | §1.3's third contribution drops "to reduce latency": it becomes a characterization of event-driven recalculation, and of the consistency it keeps. §1.2's goal says "characterize" in place of "evaluate the shift from". §4.10.1 stands, and adds that nothing is compared. The evaluation chapter takes its threats from `evaluation/THREATS.md`. |
| Logged | 2026-12-16, M2, the maintainer's steer of 2026-12-15 (#201) |

### D-048

| | |
|---|---|
| Qualification | §3.5 (p. 16), the literature's answer to RQ3: mechanisms "automatically propagate global rules, including sensitive data tagging". §3.3.3 (p. 14): tags propagate "through downstream products" (Wider et al., 2023). §2.7 (p. 10), SE: sharing "consolidated indicators without exposing the sensitive raw data that fueled them". Listing 4.2 (p. 22) has no relation between a product's tags and its inputs'. |
| What holds | **Extends** Listing 4.2. **Supersedes part of D-044**: that "the platform does not check a product's laws against its inputs'". A product version is under every law its input versions are under. Its definition can add a law, or stop an inherited one by naming it and giving a reason. Each `composition_lineage` entry carries its input's `applicable_laws`, and the required member `laws_not_inherited` holds each law that stops and why. One rule relates them, in the model and in the published `DataProductMetadata` 3.0.0: the laws the inputs carry and the product does not are exactly those it gives a reason for. The orchestrator derives both members at each recalculation, so a change in an input's laws reaches its products through the event of the input's new version. GDP stops the LGPD of its services input, and the catalog publishes that with DPV's `dpv:hasApplicability` and `dpv:hasJustification`. |
| Cited by later rows | [D-049](#d-049) |
| Impact | §4.4.2 says that obligations follow the lineage, and Listing 4.2 gains both members. §2.7's SE scenario shows GDP stopping the LGPD with its reason. Propagation with a local override is credited to Wider et al. (2023), whose overrides need central approval; the dissertation claims only the recorded reason in an immutable version, its check in the published contract, and propagation by the control plane's own events. It says that composition over several levels is argued until #38. |
| Logged | 2026-12-16, M2, #200 (ADR 0011, implemented) |

### D-049

| | |
|---|---|
| Qualification | §4.3 (p. 20): composability "ensures that governance policies and metadata standards are inherited throughout the data lifecycle". §4.4.3 (pp. 22–23): the consolidated indicator is readable without permission on its sensitive inputs. Neither says what happens when the two meet: an inherited restriction that the indicator must not keep. |
| What holds | **Refines** §4.3. Inheritance is one rule for every restriction whose values have an order: a derived product is at least as restricted as its inputs imply, and weakening it requires a reason recorded inside the version. The laws follow it already (D-048), `sensitivity_level` will (#203), and `access_control` cannot while it is free text. Retention, if it is ever added, is two restrictions with opposite orders, not one. A test fails when a governance member is added without saying where it stands. |
| Impact | §4.3 states the rule with its exception, and §4.4.3 presents the readable indicator as a recorded weakening, not as an independent declaration. Both cite the declassification literature, Daga et al. (2015), Zhao et al. (2021) and Wider et al. (2023). What may be claimed is narrow: the weakening and its reason are inside the product's immutable version, and the published contract rejects a version that hides one. §4.4.3 also says that a recorded reason does not stop inference: with a published rule and a public input, GDP gives its restricted input away (#47). |
| Logged | 2026-12-16, M2 decision: ADR 0012 (#211) |

### D-050

| | |
|---|---|
| Qualification | §1.3 (p. 2), third contribution: "A practical assessment of replacing static batch workflows with active metadata-driven orchestrators to reduce latency and maintain consistency". |
| What holds | **Refines** §1.3. **Supersedes part of D-047**: the standing of the arithmetic about schedules, which becomes a claim of the dissertation. The promised reduction in latency is replaced by an **analytical claim**, marked as such wherever it appears: a job that runs every T leaves a product stale for up to T after its input changes, however fast the job is, and a recalculation triggered by the change has no such term ([`evaluation/`](evaluation/README.md#the-analytical-claim-about-schedules)). Nothing is measured against a batch process, as D-047 decided. The claim covers one step, from a stored input version to the product. It says nothing of how the source is read, which may itself run on a schedule. |
| Impact | §1.3's third contribution says that event-driven recalculation removes the wait a schedule imposes, as an argument, and that this system's own latency is characterized, as a measurement. The two are never in the same table. §4.6 carries the argument, with Cho and Garcia-Molina (2000) for the age of a copy under periodic synchronization. §4.10.1 carries the measurement. |
| Logged | 2026-12-16, M2, the maintainer's steer of 2026-12-16 (#206) |

### D-051

| | |
|---|---|
| Qualification | The scope is stated in two ways. General: the Abstract proposes "a reference architecture" for "complex and highly heterogeneous digital ecosystems", with SEADE as "a partner validation environment", and §1.2 (p. 2) calls SEADE "an excellent testbed" and the GDP "a strict stress test". For the public sector: §1.1 (p. 1), "data products in public environments"; §1.2 (p. 1–2), the main objective, "across large-scale public environments", and goals "tailored for government data"; §1.3 (p. 2), "in the public sector"; §3.5 (p. 16–17), "tailored for complex public sector environments". |
| What holds | **Refines** the scope. **The architecture is general, and a public institution is where it is validated.** Every document states it so. An audit listed what is specific to a sector, a country or the case ([`ARCHITECTURE.md`](ARCHITECTURE.md#scope-what-is-general-and-what-is-specific)). It is outside the domain model, with two exceptions: the code of one Brazilian law (#214), and a period that is always a month (ADR 0003). A test keeps other such terms out. |
| Superseded in part by | [D-052](#d-052): "a public institution is where it is validated" |
| Impact | §1.1, §1.2's main objective and goals, §1.3 and §3.5 are rewritten to the general scope, and say why a public institution is a demanding validation. Ch. 4 presents what is specific as replaceable parts of the publication boundary, and names the two exceptions. §5.3 and the threats to validity say that generality is argued from the design, and that one deployment does not demonstrate it. |
| Logged | 2026-12-16, M2, the maintainer's decision of 2026-12-16 (#213) |

### D-052

| | |
|---|---|
| Qualification | §4.10.2 (p. 29): "Validating the generated products with the domain experts at the SEADE Foundation. This qualitative assessment focuses on whether the platform correctly captures the institutional business rules and if the structural separation (Base vs. Product) adequately fulfills their operational requirements for data sovereignty and transparency." §5.3 (p. 33) makes the same commitment, which the distilled specification records as "stakeholder alignment with SEADE domain experts" ([`DISSERTATION_CONTEXT.md`](DISSERTATION_CONTEXT.md)). The Abstract calls SEADE "a partner validation environment". |
| What holds | **Contradicts** §4.10.2 and §5.3: **the expert validation is withdrawn.** No domain practitioner reviews the design or its products. This project makes no contact with SEADE and produces nothing addressed to it. **Supersedes part of D-051**: "a public institution is where it is validated". The architecture is validated on a public institution's case, the GDP indicator, with public data and without the institution taking part. The case study stays, on IBGE's series (#226). What a review would have shown stays unverified, and threat E9 says what that is ([`evaluation/THREATS.md`](evaluation/THREATS.md)). |
| Cited by later rows | [D-058](#d-058) |
| Impact | §4.10.2 drops the validation with SEADE's experts, and §5.3 drops the stakeholder alignment. The Abstract and §1.2 stop presenting SEADE as a partner: the GDP indicator is the case, and its data is public. The threats to validity state E9 and what it leaves unverified. No sentence claims that the platform meets an institution's operational requirements, its rules or its needs for sovereignty and transparency. |
| Logged | 2026-12-19, M2, the maintainer's decision of 2026-12-19 (#215, #206) |

### D-053

| | |
|---|---|
| Qualification | §4.10.2 (p. 29) runs the GDP case "using real socio-economic data". §5.3 (p. 33): "Instead of hypothetical tests, the platform will be subjected to practical evaluations using the real data pipeline". The roadmap's third phase (Ch. 5), as distilled in [`DISSERTATION_CONTEXT.md`](DISSERTATION_CONTEXT.md), brings in "real SEADE data". |
| What holds | **Concretizes** §4.10.2 and the roadmap. The real data is IBGE's two public series, PIM-PF (table 8888) and PMS (table 5906) for São Paulo, taken from IBGE's API and not from SEADE's republication, under the federal open-data policy (Decree 8.777/2016, art. 4). From 2026-12-19 a scheduled workflow commits each series, raw, only when its bytes change, so the history of the branch `capture/ibge` is the observed revision record ([`evaluation/`](evaluation/README.md#the-case-studys-real-data)). **Gap** until #226: the platform ingests the series only once the implementations are done and reviewed, and it is then assessed whether the architecture has to adapt to them. |
| Superseded in part by | [D-054](#d-054): "From 2026-12-19 a scheduled workflow commits each series" |
| Impact | §4.10.2 names the source, the tables and the terms, and says that the corrections replayed are those observed from 2026-12-19 on. The roadmap's "real SEADE data" becomes IBGE's series. The evaluation chapter reports when the capture started and how many revisions it observed, and that the platform read real data only after its implementations were reviewed. |
| Logged | 2026-12-19, M2, the maintainer's decision of 2026-12-19 (#225, #226) |

### D-054

| | |
|---|---|
| Qualification | §4.10.2 (p. 29) runs the GDP case "using real socio-economic data", and §5.3 (p. 33) replays a retroactive correction on it. |
| What holds | **Gap**. **Supersedes part of D-053**: "From 2026-12-19 a scheduled workflow commits each series". The workflow exists, but IBGE's API refused its first run, from GitHub's hosted runner, with HTTP 403 on every request, while it serves the same requests from a workstation. Both of IBGE's API hosts answer through Cloudflare, so the refusal looks like a block on the runner's network. Nothing has been captured, the workflow is disabled, and where it runs is the maintainer's decision (R14 in [`PLAN.md`](PLAN.md)). |
| Superseded in part by | [D-057](#d-057): "Nothing has been captured, the workflow is disabled, and where it runs is the maintainer's decision" |
| Impact | None beyond D-053's while the capture does not run. If it starts later, §4.10.2 says from which date the revisions were observed. If it never runs, #64 replays only the revisions kept in `evaluation/series_revisions.csv`. |
| Logged | 2026-12-19, M2, #225, its first run |

### D-055

| | |
|---|---|
| Qualification | §4.8 (pp. 27–28): products are formalized as contracts through API catalogs (Swagger/OpenAPI). D-028 adopted Bitol's ODCS for each port's contract. Neither says what a contract holds. |
| What holds | **Concretizes** §4.8 and D-028. Each asset, a Base Data series or a product, has one ODCS v3.2.0 contract for every version of it, served by the catalog at its own URL, which is its `id`. It promises the shape of a served version (its period and its revision as the key, the domain's pattern for a period, a numeric value), the owner domain, and the update frequency as the EU concept that DCAT publishes. It does not restate access rights, applicable laws or validity, which DCAT states for each version, and names that description as its canonical URL. It states no quality rule, since none runs (threat C3). Its version is the version of this promise, not of the asset ([`METADATA_STANDARDS.md`](METADATA_STANDARDS.md#data-contracts-odcs)). |
| Cited by later rows | [D-056](#d-056) |
| Impact | §4.8 describes a contract as what every version of an asset promises, and divides the work: the contract for shape, owner and frequency, DCAT for each version's usage terms. Ch. 4's standards section lists ODCS with what it leaves out on purpose. |
| Logged | 2026-12-19, M2, #26 (part 1 of 2) |

### D-056

| | |
|---|---|
| Qualification | §4.8 (pp. 27–28): the catalog formalizes products as contracts and maps the dependencies between them, for the "Data Shop" (contribution 4). D-028 adopted Bitol's ODPS for a product and its ports. Neither says what the document is built from. |
| What holds | **Concretizes** §4.8 and D-028. Each product is published as an ODPS v1.1.0 document built from its definition, the record the orchestrator executes, so it exists before the product is first computed. Each declared dependency is an input port whose `contractId` is that input's ODCS contract id (D-055), the URL the catalog serves it at, and the product's versions are one output port under its own contract. The document carries no `version`, since nothing versions a definition until #31, and links the definition's `prov:Plan` as its transformation implementation ([`METADATA_STANDARDS.md`](METADATA_STANDARDS.md#data-products-odps)). |
| Impact | §4.8 presents the dependency map as ODPS ports naming ODCS contracts, and says that products depend only on Base Data until #38, so no product-to-product edge is shown yet. Ch. 4's standards section lists ODPS with ODCS. |
| Logged | 2026-12-19, M2, #26 (part 2 of 2) |

### D-057

| | |
|---|---|
| Qualification | §4.10.2 (p. 29) runs the GDP case "using real socio-economic data", and §5.3 (p. 33) replays a retroactive correction on it. |
| What holds | **Concretizes** §4.10.2. **Supersedes part of D-054**: "Nothing has been captured, the workflow is disabled, and where it runs is the maintainer's decision". The refusal did not recur. On 2026-12-20 a probe on three of GitHub's hosted runners fetched each of IBGE's access paths twice ([run 50655762048](https://github.com/Thales-Lobo/event-driven-data-product-architecture/actions/runs/50655762048)). Both APIs answered HTTP 200, with the same bytes on every fetch. SIDRA's web export answers every client, a workstation too, with a bot challenge. The file server, the one host without Cloudflare, holds a PDF booklet per release, not the series. The capture runs where it was written, on GitHub's hosted runners, with its requests unchanged, enabled again on 2026-12-20. |
| Impact | §4.10.2 dates the observed revisions from the capture's first commit, and reports the runs IBGE refused. If a whole interval between two releases is ever lost, it names the release that is missing. |
| Logged | 2026-12-20, M2, #225, R14 (maintainer, 2026-12-20: test IBGE's other access paths before choosing where the capture runs) |

### D-058

| | |
|---|---|
| Qualification | Abstract: "To demonstrate the technical viability and institutional utility of the proposal, Fundação SEADE serves as a partner validation environment." The Resumo says the same: "Para demonstrar a viabilidade e a utilidade institucional da proposta, a Fundação SEADE atua como ambiente parceiro de validação." D-052 quotes the sentence's second half, and contradicts only §4.10.2 and §5.3. |
| What holds | **Contradicts** the Abstract and the Resumo, extending D-052 to them: **the demonstration of institutional utility is withdrawn**, with the partner environment that was to provide it. Institutional utility was to be shown by the Foundation's participation, and nothing else in the evaluation shows it, so it has no evidence base at all. The register holds it as withdrawn (CL-034), a status added for this case, which must cite the row that withdrew the claim. Technical viability stays: the tests and the case study on public data are its evidence (CL-031). |
| Impact | The Abstract and the Resumo drop the sentence, as §1.2 drops the partner (D-052). The evaluation shows technical viability on a public institution's case, with public data, and no sentence claims institutional utility. Their closing sentences, on the public sector and the Brazilian governmental context, are expectations of the design: none may be worded as shown by an institution. |
| Logged | 2026-12-20, M2, the maintainer's decision of 2026-12-20 (#233) |

### D-059

| | |
|---|---|
| Qualification | §4.4.4 (p. 23): the platform uses "JSON Schema as the formal validation mechanism", which checks mandatory blocks and "that constraints like timestamps adhere to the correct ISO formats". |
| What holds | **Refines** §4.4.4 and D-041. The Pydantic model is the validation mechanism, and JSON Schema is its published contract, generated from it. The two accept the same documents, except for one rule JSON Schema cannot express: a product's lineage is of its own period. The schema states that rule, generated from the validator and versioned. Coercion is removed type by type, so each scalar accepts what its schema type accepts. A timestamp is RFC 3339 with an offset, in the profile Python can hold, checked by one regular expression that is also the schema's `pattern`. Nothing validates against the schema at runtime. Decided; #237, #238 and #239 build it. |
| Cited by later rows | [D-060](#d-060), [D-061](#d-061) |
| Impact | §4.4.4 names the model as the mechanism and the schema as its contract. It says which rule the contract states instead of expressing, and that ISO timestamps are checked on input. The discussion presents the stated rule as F-003's structural limit. |
| Logged | 2026-12-20, M2 decision: ADR 0013 (#178) |

### D-060

| | |
|---|---|
| Qualification | §4.4.4 (p. 23): the platform uses "JSON Schema as the formal validation mechanism", which checks mandatory blocks and "that constraints like timestamps adhere to the correct ISO formats". |
| What holds | **Refines** D-059. The rule JSON Schema cannot express is stated where a program finds it, not only in words. A keyword at the schema's root, `x-edp-unexpressedRules`, names each such rule by an IRI defined in the project's vocabulary, with its version and the schema locations of the members it relates. A schema without the keyword expresses every rule of its model. The maintainer required it when approving ADR 0013. |
| Impact | §4.4.4 says that the contract's incompleteness is detectable by a program, and the discussion presents the structural limit as detectable, not only documented. |
| Logged | 2026-12-20, M2 decision: ADR 0013 accepted (#178, #238) |

### D-061

| | |
|---|---|
| Qualification | §4.4.4 (p. 23): JSON Schema checks "that constraints like timestamps adhere to the correct ISO formats". |
| What holds | **Concretizes** §4.4.4, as D-059 decided. A timestamp is accepted only as a date-time with seconds and an offset, by one pattern that the model checks and the published schema states as `pattern`, and no number is read as a time. An integer accepts 5 and 5.0 but neither "5" nor true, and a number accepts no string or boolean. `BaseDataMetadata` moves to 3.0.0 and `DataProductMetadata` to 4.0.0. Found while building it: a bound written after a pydantic before-validator is exported as `ge` and `le`, keywords no validator knows, so the quality score's bounds would have left the contract silently. A test now fails on any exported keyword outside JSON Schema 2020-12. |
| Impact | §4.4.4 can say that timestamps are checked on input against a pattern the published schema states, and that each scalar accepts what its schema type accepts. |
| Logged | 2026-12-20, M2, #237 (ADR 0013, decisions 3 and 4, implemented) |

## Superseded whole

| Row | By |
|---|---|
| D-010 | [D-021](#d-021) |
| D-018 | [D-022](#d-022) |
| D-040 | [D-045](#d-045) |
