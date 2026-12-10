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
| `IngestionPayload` | One reading, as a connector hands it to the ingestion plane | a source connector | `api` | closed |
| `BaseDataMetadata` | A Base Data version's metadata, as stored | `api` | `catalog` | open |
| `DataProductMetadata` | A product version's metadata, as stored | `orchestrator` | `catalog` | open |
| `BaseDataUpdated` | The `data` of an `org.w3id.event-driven-data-product-architecture.base_data.updated` CloudEvent | `api` | `orchestrator`, consumers outside the image | open |
| `DataProductRecalculated` | The `data` of an `org.w3id.event-driven-data-product-architecture.data_product.recalculated` CloudEvent | `orchestrator` | consumers outside the image (the demo, the end-to-end tests) | open |

### Readers

- **Every write is closed.** A record or an event must be built from its `extra="forbid"` model
  before it is persisted or published: the platform never writes a member its schema does not
  declare.
- **A closed reader** must reject a document with a member its schema does not declare, at any
  depth. The ingestion plane reads payloads this way.
- **An open reader** reads what another plane wrote, or reads from outside the image. It must apply
  three steps, in this order:
  1. **Check the version.** If the document names its schema (an event's `dataschema`), that must
     be the schema the reader expects, at a major version the reader knows. Otherwise the reader
     refuses the document. An event without `dataschema` is at version 1-0-0.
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
  reader. The SQL consumption views read it by path, outside Python, so every path they read must be
  a member of the model stored in that table. They publish only the members they name. A record
  schema's first major version must therefore update the views with it.
  `tests/unit/test_read_paths.py` checks both.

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
  PATCH version.
- To change a schema: change the model, declare the new version in
  `adapters/standards/json_schema.py`, and run `uv run python scripts/export_schemas.py`, which
  writes the new file and never rewrites a published one. The `schemas` CI job checks the rest.

### Events name their schema

- Every CloudEvent the platform publishes must carry `dataschema`. Its value is the `$id` of the
  schema of its `data`, at the version the writer declares.
- The `data` of every published event must be valid against the schema its `dataschema` names.
- Stored records do not name their schema yet. They are all at major version 1, and the first
  major change to `BaseDataMetadata` or `DataProductMetadata` must make records name their schema
  (ADR 0005, decision 5).
