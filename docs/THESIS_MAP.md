# Thesis map

**Question:** which research question does each part of the work answer, and where does it go in
the dissertation? **Reader:** the author writing the dissertation section by section, and the
committee tracing an answer to its evidence.

## How to use

- **Writing a section:** read its row under [Sections](#sections). Start from the qualification's
  text ([`DISSERTATION_CONTEXT.md`](DISSERTATION_CONTEXT.md)), then read, in order:
  1. the decisions ([`adr/`](adr/));
  2. the departures, as they hold now ([`DIVERGENCES_IN_FORCE.md`](DIVERGENCES_IN_FORCE.md),
     generated from [`DIVERGENCE_LOG.md`](DIVERGENCE_LOG.md));
  3. the findings ([`FINDINGS.md`](FINDINGS.md));
  4. the evidence.
- **Answering a research question:** read its row under
  [Research questions](#research-questions).
- **Asserting something:** it needs a row in [`evaluation/CLAIMS.md`](evaluation/CLAIMS.md), which says
  what supports it and whether it may be written yet.
- **Sections are provisional.** They follow the qualification's outline (Ch. 1, 2, 4 and 5). Two
  are added that a dissertation has and a qualification does not: the method by which the
  artifact was built and recorded, and the results.
- **Coverage is checked.** Every ADR, divergence row and finding appears here at least once, and
  the `record` job fails otherwise
  ([ADR 0008](adr/0008-the-record-changes-only-forward.md), decision 7).
- **What a row adds.** A divergence row cites its qualification section in its first column. Here
  it gains the research question and the dissertation section.

## Research questions

The questions are those of §3.1 (p. 11–12), with the requirements of §2.7 each one covers.

| RQ | Question | Requirements | Answered by | Findings |
|---|---|---|---|---|
| RQ1 | What characterizes a data product in a decentralized architecture? | OS, DI | The two kinds of record and their metadata (`domain/metadata.py`, [`SPEC.md`](SPEC.md)); identity per period ([ADR 0003](adr/0003-reference-periods.md)); discovery on the catalog plane, as DCAT 3 series, periods and revisions ([`API.md`](API.md), [`METADATA_STANDARDS.md`](METADATA_STANDARDS.md)) | — |
| RQ2 | What structure and lifecycle ensure autonomy and interoperability? | IN, GV | Three planes from one image ([ADR 0001](adr/0001-baseline-architecture.md), [`ARCHITECTURE.md`](ARCHITECTURE.md), `tests/unit/test_architecture.py`); thin CloudEvents on a declared topology; schemas and their compatibility policy ([ADR 0005](adr/0005-schema-compatibility.md), [`schemas/`](schemas/)); one standard per metadata concern ([ADR 0007](adr/0007-metadata-standards-restated.md)), in the project's own namespace ([ADR 0006](adr/0006-project-identifier.md)); versions per period | F-001 |
| RQ3 | How can federated governance be implemented and enforced technologically? | GV, SE, DQ | Closed models at every write and open readers between planes (ADR 0005); access by sensitivity at the SQL port (`infrastructure/consumption_views.py`); the business-rule registry; the DCAT 3 profile ([`PROFILE.md`](PROFILE.md)); restrictions that follow the lineage, each weakening with its reason ([ADR 0012](adr/0012-restrictions-are-inherited.md), applied to laws by [ADR 0011](adr/0011-laws-propagate-with-recorded-breaks.md)) | F-001, F-002, F-003 |
| RQ4 | What must metadata capture, and which mechanisms ensure end-to-end traceability and automated operations? | TR, AU | Composition lineage pinned by period and version; derived run identifiers (ADR 0003); the PROV-O and OpenLineage projections; the event-driven control plane and its latency metric ([`OBSERVABILITY.md`](OBSERVABILITY.md)); the retroactive-correction scenario ([`WALKTHROUGH.md`](WALKTHROUGH.md)) | F-001 |

## Sections

| Dissertation section (provisional) | Qualification | RQ | Decisions | Divergences | Findings | Evidence |
|---|---|---|---|---|---|---|
| Introduction: objectives and contributions | §1.2, §1.3 | all | ADR 0007 | D-013, D-015, D-027, D-028, D-037, D-047, D-050, D-051, D-052, D-058 | F-001 | `PROFILE.md` |
| Background: the metadata dimensions | §2.4 | RQ1, RQ4 | ADR 0010 | D-004, D-032, D-040, D-044, D-045, D-046 | — | `domain/metadata.py` |
| Background: standards | §2.5 | RQ2 | ADR 0004 (superseded), ADR 0006, ADR 0007, ADR 0009, ADR 0010 | D-013, D-027, D-034, D-036, D-037, D-042, D-044 | — | `METADATA_STANDARDS.md`, `PROFILE.md`, `vocab.ttl`, `tests/unit/test_datacube.py` |
| Background: governance and the requirements | §2.6, §2.7, §3.5 | RQ3 | ADR 0010, ADR 0011, ADR 0012 | D-017, D-024, D-043, D-044, D-048, D-049 | F-003 | `tests/unit/test_restrictions.py` |
| Proposal: layers and composability | §4.1–§4.3 | RQ1, RQ2 | ADR 0003, ADR 0012 | D-006, D-009, D-012, D-049 | — | `ARCHITECTURE.md` |
| Proposal: Base Data and product metadata (Listings 4.1, 4.2) | §4.4.1, §4.4.2 | RQ1, RQ4 | ADR 0003, ADR 0007, ADR 0011 | D-003, D-004, D-005, D-010, D-011, D-018, D-019, D-021, D-022, D-032, D-036, D-046, D-048 | F-001 | `SPEC.md`, `schemas/`, `tests/unit/test_metadata.py` |
| Proposal: traceability across standards | §4.4 | RQ4 | ADR 0003, ADR 0006 | D-014, D-030, D-034 | — | `tests/unit/test_identity.py`, `tests/unit/test_projections.py` |
| Proposal: access control | §4.4.3 | RQ3 | ADR 0012 | D-012, D-024, D-049 | — | `tests/integration/test_consumption_port.py` |
| Proposal: validation | §4.4.4 | RQ3 | ADR 0005, ADR 0007, ADR 0010, ADR 0011, ADR 0013 | D-008, D-017, D-026, D-033, D-035, D-039, D-040, D-041, D-043, D-044, D-045, D-046, D-048, D-059, D-060, D-061 | F-001, F-002, F-003 | `SPEC.md`, `tests/unit/test_json_schema.py`, `tests/unit/test_read_paths.py` |
| Proposal: ingestion and refinement | §4.5 | RQ2, RQ4 | — | D-006, D-007, D-011, D-039 | F-001 | `adapters/sources/` |
| Proposal: messaging | §4.6 | RQ2, RQ4 | ADR 0006 | D-002, D-005, D-009, D-016, D-020, D-028, D-029, D-030, D-031, D-034, D-050 | — | `tests/unit/test_cloudevents.py`, `tests/integration/test_at_least_once.py`, `tests/integration/test_topology.py` |
| Proposal: persistence and re-runability | §4.7 | RQ4 | ADR 0003, ADR 0009 | D-003, D-006, D-018, D-022, D-038, D-042 | F-001 | `tests/unit/test_definitions.py` |
| Proposal: discovery | §4.8 | RQ1, RQ2 | ADR 0007 | D-013, D-015, D-028, D-055, D-056 | — | `API.md`, `tests/integration/test_catalog_routes.py`, `tests/unit/test_contracts.py`, `tests/unit/test_products_odps.py` |
| Proposal: the deployment view (Fig. 4.1) | Ch. 4 | RQ2 | ADR 0001 | D-001, D-007, D-017, D-025 | — | `ARCHITECTURE.md`, `tests/unit/test_architecture.py` |
| Evaluation | §4.10, §5.3 | all | — | D-010, D-015, D-018, D-020, D-023, D-047, D-050, D-051, D-052, D-053, D-054, D-057, D-058 | F-001, F-002, F-003, F-004 | `evaluation/`, with its threats to validity, its ledger of measures and the register of claims; #52, #53, #54, #64, #152, #225, #226; `tests/e2e/test_gdp_propagation.py`, `WALKTHROUGH.md` |
| Method: how the artifact was built and recorded | — (added by the dissertation) | — | ADR 0002, ADR 0008 | — | F-002, F-004 | `CONTRIBUTING.md`, `TESTING.md`, `scripts/check_record.py`, `scripts/check_plan_sync.py`, `scripts/check_claims.py` |
| Results and discussion | — (added by the dissertation) | all | — | D-018, D-035, D-038, D-043, D-046 | F-001, F-002, F-003, F-004 | `FINDINGS.md` |
