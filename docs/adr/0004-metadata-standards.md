# ADR 0004: A standard for each metadata concern, at the boundary

- Date: 2026-12-07
- Status: superseded by [ADR 0007](0007-metadata-standards-restated.md) (2026-12-10), whose context
  names the premise that stopped holding. Accepted 2026-12-07; decision 3's "No forward
  compatibility" was superseded by ADR 0005 (2026-12-09).
- Implementation: #24 (decision 2), #133 and #134 (decision 6), #25 (decision 3), #27 (decision 5),
  #26 (decision 4).
- Continues D-013: a standard is a projection of the canonical model, never its stored form.

## Context and problem statement

The qualification asks the metadata model to rest on recognized standards. It names four:

- DCAT 3 (§1.2, §2.5);
- a Dublin Core extension with descriptors for completeness, validity and usage restrictions, following
  Silva et al. (2024) (§1.3, §2.5);
- JSON Schema validated against a central schema registry (§4.4.4);
- OpenAPI as the discovery contract (§4.8).

It does not say which standard carries which of the four dimensions (§2.4), or the provenance, the
lineage, the control-plane events or the product definitions.

Part of this is answered (D-013, [`METADATA_STANDARDS.md`](../METADATA_STANDARDS.md)). The catalog
projects every record onto DCAT 3, Dublin Core terms, PROV-O with ProvONE, DQV, ODRL, schema.org and
OpenLineage. CI checks that every term published is defined in its vocabulary (#123), and that every
OpenLineage event is valid against the spec (#124). Five questions remain open:

1. The control-plane messages have no envelope. They carry the value and the full lineage, not the
   notification §4.6 describes (the resource id and the new version's timestamp).
2. Validation is Pydantic in the writing process (D-008), with no language-neutral schema and no
   registry.
3. Products are "contracts" (§1.2, §4.8) only through OpenAPI, which describes how to call the API,
   not what a product's data promises.
4. An indicator such as GDP has statistical vocabularies of its own, and none is used.
5. The Dublin Core extension is not implemented (D-013).

Silva et al. (2024) was read for this ADR (SBBD 2024, short paper, pp. 876–882,
doi:10.5753/sbbd.2024.243162).

- **What it proposes.** 31 elements for cataloguing Brazilian government data sources in the Céos
  project: 11 Dublin Core elements and 20 new descriptors.
- **How it publishes them.** As a figure only: no RDF, no namespace.
- **Status.** It leaves them to be evaluated: "os elementos selecionados devem ainda ser avaliados".
- **The three descriptors the qualification names are among them:**
  - *Completude*: the share of fields filled rather than null.
  - *Validade*: whether a resource is current. The paper relates it to "a diferença entre a
    periodicidade e a data de modificação do recurso".
  - The usage descriptors *Direitos* (access rights), *Licença* and *Limitações*.
- **A citation problem.** The qualification's bibliography gives the paper other co-authors and
  other pages (D-027).

## Decision drivers

- **The internal model stays canonical**, and `domain/` knows no standard (D-013,
  `test_architecture.py`). A standard is adopted only as a projection computed from the persisted
  record, so two projections of one version cannot disagree.
- **A recognized authority** (W3C, DCMI, CNCF, LF AI & Data, the SDMX sponsors), not a vendor's
  format.
- **Conformance that CI can check offline**, as #123 and #124 check DCAT, PROV-O and OpenLineage. A
  claim the tests cannot check is one the dissertation cannot defend.
- **A reader for every projection**: a tool, a requirement (IN, TR, AU, GV) or an evaluation scenario.
  Each projection costs code, tests and a claim to defend.

## Considered options

1. **The canonical model, projected onto one standard per concern** (chosen). It continues D-013.
2. **One standard as the stored model**: DCAT and PROV as RDF, or an ODPS document. Rejected, for two
   reasons:
   - No standard covers the operational dimension (D-013).
   - Storing one gives up `extra="forbid"` validation, JSONB queries and immutability by INSERT,
     which are the contribution.
3. **Every candidate standard, everywhere.** Rejected. A projection with no reader adds surface
   without evidence. Overlapping projections publish one fact twice in two vocabularies, with no
   reader for the second: DDI beside SDMX, or a timeliness score beside `dct:valid`.

## Decision

| Concern | Standard | Where |
|---|---|---|
| Technical, operational, business, governance | DCAT 3, Dublin Core terms, DQV, SKOS, ODRL; schema.org for web search | done (D-013) |
| Provenance and lineage | W3C PROV-O with ProvONE types; OpenLineage for lineage tools | done (#123, #124) |
| Control-plane events | CloudEvents 1.0.2, Kafka protocol binding, structured content mode | #24 |
| Record and event shapes | JSON Schema 2020-12, versioned in the repository; no runtime registry | #25 |
| Product contracts | Bitol ODPS for the product and its ports, ODCS for each port's contract | #26 |
| Statistical description | W3C RDF Data Cube, with the SDMX content-oriented concepts | #27 |
| API discovery | OpenAPI (§4.8) | done |
| Public-sector descriptors | A Dublin Core application profile: completeness, validity, usage restrictions | #133, #134 |

1. **The four dimensions, provenance and lineage keep the mapping they have.** Each field's term is
   in [`METADATA_STANDARDS.md`](../METADATA_STANDARDS.md), and #123 and #124 check it. No standard
   covers the operational dimension. That remains a finding, not a gap: its fields map where a term
   exists and fall back to `edp:` where none does.

2. **The control-plane events become CloudEvents, in structured mode.** Each message is a CloudEvent
   in the Kafka protocol binding's structured content mode. The whole event, attributes and data, is
   one JSON document in the record value (`content-type: application/cloudevents+json`).
   - **`id` is derived**, as run ids are (D-014): it is the event's URI,
     `{base}/events/{type}/{id}/{P}/{v}`. A redelivered or re-published notification of one version
     therefore has the same `source` and `id`, which CloudEvents lets a consumer treat as a
     duplicate. #49's idempotent consumption builds on this.
   - **The other attributes.** `subject` names the asset version, `time` is the commit time, and
     `dataschema` is the JSON Schema of `data` (#25).
   - **`data` is thin** (§4.6): the version's key, not its value or its lineage. A consumer reads
     those from the store or the catalog.
   - **The Kafka key stays the entity id.** By default the binding keeps the key the producer
     supplies.
   - **Why structured, not binary.** On Kafka 0.11 and later the binding lets the sender choose
     either mode.
     - Structured keeps the event in one document. One JSON Schema validation in CI then covers its
       attributes and its data. A dead-lettered copy (#49) also keeps its envelope without copying
       headers.
     - Binary would leave the payload unchanged, and would let a router read headers without
       parsing. Neither matters here, since every consumer is the platform's own.

3. **Validation uses versioned JSON Schemas; no schema registry runs.** §4.4.4 asks for validation
   against "a central schema registry (the orchestrator engine or e.g. a Kafka Schema Registry)".
   This decision makes the first option concrete: the platform is the registry.
   - **How it is checked.** The Pydantic models remain the validators: they reject malformed
     metadata in the process that writes it, before it is persisted or published. They are exported
     as JSON Schema 2020-12 to `docs/schemas/`, one directory per version. A published version never
     changes, and each schema has an `$id` that resolves. CI fails when the export is stale or a
     schema is invalid (#25).
   - **Compatibility.** Evolution is backward compatible within a major version: a new version only
     adds optional properties, so it accepts every document the previous one accepted. Two readers
     need this: the orchestrator, which may replay events retained from before an upgrade, and the
     catalog, which reads immutable versions written under any earlier schema.
   - **No forward compatibility.** One image runs all three planes, so producers and consumers
     upgrade together. A breaking change is a new major version. *Superseded by ADR 0005*: since
     #144, events have readers outside the image, and the planes are meant to change apart, so
     readers of another plane's output are open.
   - **Why no registry.** A registry service (Confluent Schema Registry, Apicurio) coordinates
     producers that are deployed independently: it checks compatibility when a schema is registered,
     and every message carries a schema id. Here every producer is in this repository, so CI runs
     the same check before merge. A registry would also cost three things:
     - another container on the write path, whose outage would stop ingestion;
     - in Confluent's wire format, a magic byte and a schema id before every value, so a value would
       no longer be a JSON document;
     - nothing in return while every producer lives here.
   - **When to revisit.** When a producer outside this repository publishes to the control plane. A
     registry earns its cost in that case.

4. **The product contract uses ODPS and ODCS.** OpenAPI (§4.8) describes how to call the API. What a
   product's data promises is described by Bitol's two standards, both LF AI & Data projects that
   publish JSON Schemas:
   - The Open Data Product Standard (ODPS) describes a product and its input and output ports.
   - Each port names the Open Data Contract Standard (ODCS) contract that governs it: the schema,
     quality rules by dimension, service levels, and usage and limitations.

   #26 publishes, from the same records the orchestrator executes:
   - each product definition as an ODPS document, whose input ports reference the ODCS contracts of
     its dependencies;
   - each asset's ODCS contract.

   #26 validates both offline against the pinned schemas, as #124 does for OpenLineage. The
   dependency map between products that the "Data Shop" needs (§4.8, contribution 4) then exists in
   a standard form. On 2026-12-07 the current versions are ODPS v1.1.0 and ODCS v3.2.0.

5. **The statistical description uses RDF Data Cube with SDMX concepts. DDI is not adopted.** An
   indicator published per reference period is a statistical time series.
   - **SDMX and Data Cube.** SDMX (ISO 17369) is the standard for exchanging statistical series. The
     W3C RDF Data Cube vocabulary (a Recommendation) is "compatible with the cube model that
     underlies SDMX".
   - **What #27 publishes.** Each product as a `qb:DataSet`, with a structure whose dimension is the
     reference period and whose measure is the value, in the SDMX-RDF concept terms. It reuses the
     JSON-LD publication and #123's term check. #27 also decides how revisions appear.
   - **No SDMX-ML or SDMX-JSON messages.** They need a maintenance agency, code lists and a structure
     definition held in a registry, and no reader in the case study consumes them. Data Cube mirrors
     SDMX's structure, so that path stays open.
   - **No DDI.** DDI-Codebook and DDI-Lifecycle document surveys and their microdata, and DDI-CDI
     integrates data across domains. The platform publishes aggregate indicators, which SDMX
     describes.

6. **The Dublin Core extension is a profile of three descriptors.** It is an application profile,
   DCMI's mechanism for a domain-specific extension, and covers only the three descriptor families
   the qualification names. Each descriptor reuses a DCMI or W3C term; none is minted.
   - **Completeness** is a `dqv:QualityMeasurement` in the dimension `ldqd:completeness`, which the
     DQV dimensions define as "the degree to which all required information is present". It is
     computed, never declared:
     - for a product, the share of its definition's dependencies that its lineage covers;
     - for Base Data, the share of the observation's required fields that are present.

     Today both are 1 by construction. A product with a missing input is skipped (ADR 0003, decision
     3), and a connector rejects empty input. The descriptor makes an enforced invariant visible and
     checkable by a consumer. It becomes informative when a source delivers many rows (M3, #35).
   - **Validity** is `dct:valid`, the paper's definition made computable. The interval runs from the
     version's `last_refresh` to one update period later. A product's interval ends when its
     earliest-ending input's ends, since an indicator is only current while all its inputs are.
     - The interval is fixed for an immutable version. A timeliness score would change with the
       clock.
     - It needs a declared periodicity. Today `update_frequency` is never declared, so it is always
       `on_demand`. #133 lets the producer declare it, as Listing 4.1 has it.
   - **Usage restrictions** are terms already published: `dct:accessRights` (from
     `sensitivity_level`) and the ODRL policy (`odrl:hasPolicy`, from `access_control`). Unlike the
     paper's free-text *Limitações*, a consumer can act on them. `dct:license` is added when the
     governance metadata declares a licence; none is declared today, and none is invented.
   - **The paper's other 26 elements are out of scope.** Six are already published under the term
     the platform uses: *Data de modificação* (`dct:modified`), *Periodicidade de Atualização*
     (`dct:accrualPeriodicity`), *Formato* (`dcat:mediaType`), *Resumo* (`dct:description`), *Fonte*
     (`dct:source`) and *Tema* (`dcat:theme`). Several others describe a research team's working
     catalogue: *Fórum de Discussão*, *Repositório de Código*, *Utilizador*, *Amostra de Dados*.
   - **The profile is published machine-readable.** It is a DCMI Tabular Application Profile
     (DCTAP) in `docs/schemas/`, where the paper offers a figure. A test reads it and fails when a
     published document lacks a profiled property (#134).
   - **Who evaluates it.** The descriptors come from Silva et al. (2024). Their evaluation, which is
     contribution 2, is the dissertation's (M6), against DQ, AU and IN.

## Consequences

- Good: every concern has one standard with an authority, a reader and a CI check that runs offline.
- Good: contribution 2 gets an implementation that is machine-readable and tested, where its source
  offers a figure.
- Good: derived event ids make a duplicate notification detectable (#49), as derived run ids made
  re-emitted lineage idempotent (D-014).
- Bad: #24 changes the event format. Events retained in Kafka from before it would no longer parse,
  and a failed event is retried in place forever. #24 therefore documents a reset, as ADR 0003
  decision 9 did.
- Bad: four new projections (CloudEvents, ODPS with ODCS, Data Cube, the profile). Each brings pinned
  schemas or vocabularies to re-pin when its standard releases.
- Bad: completeness reads 1 everywhere until a source has many rows, and validity needs a payload
  change (#133).
- Scheduling: #24 and #133 come before #25, so the schemas are exported once, against the final
  event and payload shapes. Then #25, #134, #27, #26 and #28.

## Confirmation

- Decision 1: `tests/unit/test_projections.py` (#123) and `tests/unit/test_openlineage.py` (#124);
  `tests/unit/test_architecture.py` keeps `domain/` free of every standard.
- Decision 2: #24 validates every message offline against the pinned CloudEvents JSON Schema. It
  also asserts that `id` is a function of the version's key and that the Kafka key is the entity id.
- Decision 3: #25's CI check fails on a stale export, an invalid schema, or a change to a published
  version. `docker-compose.yml` has no registry service.
- Decision 4: #26 validates every ODPS and ODCS document against the pinned Bitol schemas.
- Decision 5: #27 adds the Data Cube and SDMX-RDF vocabularies to #123's term check.
- Decision 6: #134's test reads the DCTAP profile and fails when a published document lacks a
  profiled property.

## Amendments

- 2026-12-11 (#171): **Disclosure** ([ADR 0008](0008-the-record-changes-only-forward.md),
  decision 4). This ADR was accepted in #135 on 2026-12-07. #148 then edited decision 3 in place:
  it marked the "No forward compatibility" bullet superseded by ADR 0005 and said why. The status
  line records the supersession, not the edit to the body. #163 changed only the status lines.
  `git log -p --follow` on this file shows both.
