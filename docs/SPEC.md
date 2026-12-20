# Specification

**Question:** what exactly must a record, a payload or an event be to be valid, and which changes
to its schema break which reader? **Reader:** whoever writes a producer, a consumer or a schema
change, and the committee checking that the dissertation's validation claim (§4.4.4) is enforced.

This document is normative: "must" is a rule. The rules under "Schemas" were decided before they
were implemented, as the maintainer asked (2026-12-09). #25 enforces each of them with a test or a
CI check. The rationale is in [ADR 0005](adr/0005-schema-compatibility.md). #28 adds the metadata
model field by field: its four dimensions, provenance and lineage.

## Schemas

### What is published

Each model that crosses a boundary is published as a JSON Schema 2020-12 document under
[`schemas/edp/`](schemas/edp/). The Pydantic models in `domain/` are the validators at runtime,
and each schema is their export, at the version `adapters/standards/json_schema.py` declares for
it.

| Schema | Describes | Written by | Read by | Reader |
|---|---|---|---|---|
| `IngestionPayload` | One reading, as a connector hands it to the ingestion plane | a source connector in this repository (no producer outside it exists yet: D-039) | `api` | closed |
| `BaseDataMetadata` | A Base Data version's metadata, as stored | `api` | `catalog`; `orchestrator`, for the laws a product inherits | open |
| `DataProductMetadata` | A product version's metadata, as stored | `orchestrator` | `catalog` | open |
| `BaseDataUpdated` | The `data` of an `org.w3id.event-driven-data-product-architecture.base_data.updated` CloudEvent | `api` | `orchestrator`, consumers outside the image | open |
| `DataProductRecalculated` | The `data` of an `org.w3id.event-driven-data-product-architecture.data_product.recalculated` CloudEvent | `orchestrator` | consumers outside the image (the demo, the end-to-end tests) | open |

A product definition, the metadata the control plane executes, is not published yet and is
validated by no model (D-039). #176 gives it both.

### What a schema does not express

A schema is the published contract of its model, not the model. [ADR 0013](adr/0013-what-a-published-schema-promises.md)
decides what it promises against the validator: the two accept the same JSON documents, except where
the model enforces a rule that JSON Schema 2020-12 cannot express, and the schema states each such
rule where a program finds it. `tests/unit/test_schema_agreement.py` shows that they agree on a corpus
of mutated documents, and `tests/unit/test_schema_rules.py` fails on a validator of a published model
that the schema neither expresses nor states.

- **Rules across members.** `DataProductMetadata` requires every lineage entry to be of the
  product's reference period (`require_aligned`, `domain/metadata.py`). JSON Schema 2020-12 has no
  keyword that compares two members over an open domain, so a schema validator accepts a product
  computed from another period's input. The schema states the rule at its root, in
  `x-edp-unexpressedRules`. Each item has four members:
  - `rule`: an IRI defined in [`vocab.ttl`](vocab.ttl);
  - `version`: pinned by a digest of the validator's code, so a change to that code fails a test until
    it is recorded;
  - `relates`: the members the rule relates, as JSON Pointer fragments that resolve in the schema;
  - `statement`: the rule in words.

  A schema without the keyword expresses every rule of its model. `tests/unit/test_unexpressed_rules.py`
  reads the keyword as a reader would, from the published files alone, with
  `scripts/schema_locations.py` mapping a document's members to the schema locations `relates` names.
  The rule on inherited laws also compares two members, and it *is* in the schema: the laws are a
  small closed set, so the schema has one clause per law (ADR 0011; F-003).
- **An Ajv reader declares the keyword.** JSON Schema 2020-12 lets a validator collect an unknown
  keyword as an annotation, as Python's `jsonschema` does. Ajv's default strict mode refuses one, `x-`
  prefix included, so an Ajv reader calls `ajv.addKeyword("x-edp-unexpressedRules")` before compiling
  a product schema. It already registered `date-time`, which Ajv's strict mode also refuses unknown
  (`ajv-formats`). Checked with Ajv 8.20.0 and ajv-formats 3.0.1 on 2026-12-20.
- **Timestamps and scalars (#237).** A timestamp's form is a `pattern`, the same expression the model
  checks, and `format: date-time` stays an annotation that a validator need not assert. Each scalar
  accepts what its schema type accepts: no numeric string for a number, no Unix epoch for a time.
- **Versions.** The `schemas` job classifies a version by its schema. Until #239 gives a stated rule's
  changes their levels (ADR 0013, decision 6), any change to the keyword is MAJOR, the level the
  classifier gives what it cannot classify: never too lenient, and too strict for a rewording, which
  decision 6 makes PATCH.

### Readers

- **Every write is closed.** A record or an event must be built from its `extra="forbid"` model
  before it is persisted or published: the platform never writes a member its schema does not
  declare.
- **A closed reader** must reject a document with a member its schema does not declare, at any
  depth. The ingestion plane reads payloads this way.
- **An open reader** reads what another plane wrote, or reads from outside the image. What it
  discards is a lag, not a loss: the stored record keeps the member, and a reader publishes it once
  it is upgraded. It must apply three steps, in this order:
  1. **Check the version.** If the document names its schema (an event's `dataschema`, a stored
     record's `metadata_schema`), that must be the schema the reader expects, at a major version
     the reader knows. Otherwise the reader refuses the document before reading a member. An event
     without `dataschema` is at version 1-0-0. Every stored record names its schema.
  2. **Discard unknown members.** The reader discards every member its schema does not declare, at
     any depth. An event's unknown context attributes, such as CloudEvents extensions, are
     discarded too.
  3. **Validate the rest strictly.** The strict model validates what remains, exactly as the writer
     did: types, required members and constraints. `specversion` must be `1.0`, and `type` must be
     the one the reader expects.
- The models in `domain/` keep `extra="forbid"`. Open reading happens where a document is
  deserialized, never by relaxing a model.
- The catalog publishes a record's metadata as its model reads it: a member it does not know is
  not published, and what it publishes has been validated.
- **No read path bypasses the model.** In Python, stored metadata is read only through the open
  reader for records, `read_record`, which checks the named schema first. The SQL consumption
  views read it by path, outside Python, so every path they read must be a member of the model
  stored in that table. They publish only the members they name. A record
  schema's first major version must therefore update the views with it.
  `tests/unit/test_read_paths.py` checks both.
- The views check paths, not values. A value was validated when its record was written, and a
  record is never updated, so what can drift is the path, and a value changes shape only in a new
  major version. Serving BI from a Python endpoint that validates was rejected: the views are the
  consumption port's access control (D-012, D-024), so it would trade a boundary the database
  enforces for one the application enforces.

### What refusal does today

A refusal does not yet look the same at every boundary. #179 makes each one a client error or a
dead letter. Until then:

| Boundary | Refused | What happens |
|---|---|---|
| Ingestion (`api`, closed) | a payload its model rejects | `422`, with the validation errors |
| Ingestion (`api`, closed) | source content a connector cannot parse: an empty file, a non-numeric value, a malformed TXT line | `ValueError`, answered `500` |
| Orchestrator (open) | an event, or an input's stored record, of an unknown schema or major version (`UnknownSchemaError`), or one its model rejects | retried in place like any failure, so it blocks its partition until the dead-letter topic (#49, D-020) |
| Catalog (open) | a stored record of another schema or major version (`UnknownSchemaError`), or one its model rejects | not handled: the request fails with `500`, and one such record fails a whole listing |

A refusal that will fail every time is retried like a transient failure. D-020 accepts that
head-of-line cost until #49.

### What breaks a reader

A schema's version number says whether its readers can absorb a change. Which changes they can
absorb depends on which side changes first. The ingestion plane is a closed reader that owns its
schema, so it changes before the connectors that write to it. For events and records the writer
changes first, so their open readers may still run the previous version.

| Change | Closed reader, changes first (`IngestionPayload`) | Open readers, change after the writer (events, records) |
|---|---|---|
| Add an optional member | MINOR | MINOR |
| Add a required member | MAJOR: an old document lacks it | MAJOR: an old document lacks it |
| Make an optional member required | MAJOR: an old document may lack it | MAJOR: an old document may lack it |
| Remove an optional member | MAJOR: a writer still sending it is rejected | MINOR: old documents still carry it, and readers discard it |
| Remove a required member | MAJOR: a writer still sending it is rejected | MAJOR: a reader not yet upgraded still requires it |
| Widen a member: make it optional, accept `null`, add an enum value, loosen a bound, widen its type | MINOR: every old document stays valid | MAJOR: a reader not yet upgraded validates the new value strictly and rejects it |
| Narrow a member: the reverse of any widening | MAJOR | MAJOR |
| Rename a member | MAJOR | MAJOR: a reader would silently lose the value under its old name |
| Change a member's default | MAJOR: a reader fills a missing member with it, so an old document changes meaning | MAJOR, for the same reason |
| Change annotations only (`description`, `title`, `examples`) | PATCH | PATCH |

- A removed member's name is retired. No later version of the schema may reuse it, because a
  reader of an old document would give the old value the new meaning.
- A change that spans several rows takes the highest level among them. A difference the CI check
  cannot classify counts as MAJOR.
- A version that removes a member and adds another to the same object counts as a rename, so
  MAJOR: a diff cannot tell a rename from two unrelated edits. Unrelated edits go in two
  versions.
- The `schemas` CI job classifies each version of a schema against the one before it, by its
  reader, and fails when the version number moved by less than the change needs
  (`scripts/schema_versions.py`).

### Versions and identity

- Every schema is versioned on its own, by Semantic Versioning 2.0.0: MAJOR, MINOR and PATCH as in
  the table above.
- A published version must never change and must never be removed. Any change publishes a new
  version.
- Version `X.Y.Z` of schema `Name` lives at `docs/schemas/edp/X-Y-Z/Name.json`. Its `$id` is that
  file's URL on `main`:
  `https://raw.githubusercontent.com/Thales-Lobo/event-driven-data-product-architecture/main/docs/schemas/edp/X-Y-Z/Name.json`.
- A schema file is self-contained: every definition it uses is bundled under its `$defs`.
- The export of each model must equal, byte for byte, the file at the version the code declares
  for it. Its annotations are part of it: a changed description, even a nested model's, is a
  PATCH version. They are kept because they explain each member to the schema's readers. The cost
  is that a cosmetic edit, or a Pydantic upgrade that changes how schemas are generated, needs a
  PATCH version, which CI asks for.
- To change a schema: change the model, declare the new version in
  `adapters/standards/json_schema.py`, and run `uv run python scripts/export_schemas.py`, which
  writes the new file and never rewrites a published one. The `schemas` CI job checks the rest.

### Events name their schema

- Every CloudEvent the platform publishes must carry `dataschema`. Its value is the `$id` of the
  schema of its `data`, at the version the writer declares.
- The `data` of every published event must be valid against the schema its `dataschema` names.
- Every stored Base Data and product record must name its schema: beside its metadata, it
  stores the `$id` of the schema its writer exported (`metadata_schema`, ADR 0005, decision 5).
  Records name it from #177 on, before the first major change to `BaseDataMetadata` or
  `DataProductMetadata` (ADR 0010), so that a reader can refuse that major.
