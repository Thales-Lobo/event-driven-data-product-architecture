# ADR 0005: Schema compatibility and identity: closed where data enters, open between planes

- Date: 2026-12-09
- Status: accepted. The maintainer set the direction (2026-12-09): strict where validation is
  governance, tolerant where internal events are consumed, the asymmetry stated, and every schema
  identified by a versioned, resolvable `$id` that each event's `dataschema` names. This ADR makes
  it precise and refines it in three places (decision 1). It may be rejected in review.
- Supersedes ADR 0004, decision 3, in one bullet ("No forward compatibility"). The rest of that
  decision stands: the platform is the registry, and no registry service runs.
- Implementation: #25. The rules are normative in [`SPEC.md`](../SPEC.md), "Schemas".

## Context and problem statement

Issue #25 exports the models as JSON Schema. Before any schema is written, two things must be
fixed, because every later M2 change is classified by them: what counts as a breaking change, and
how a schema is named.

`extra="forbid"` makes every reader of these models **closed**: it rejects a document carrying a
member its schema does not declare. A closed reader therefore has to be upgraded before any writer
adds a member. Whether that is acceptable depends on who changes first.

- **The ingestion payload.** The platform reads it and owns its schema, so the reader changes
  first. Closed reading costs nothing on an addition, and rejecting the unexpected is the
  governance §4.4.4 asks for.
- **Events.** The writer changes first: `api` and `orchestrator` publish, and the readers are the
  orchestrator plus consumers outside the image. Since #144 the demo reads events from a checkout
  on the host, and since #147 so do the end-to-end tests. Under closed reading, a member added to
  an event breaks every reader not yet upgraded.
- **Stored records.** The same holds: `api` and `orchestrator` write them, and `catalog` reads
  them.

ADR 0004 decision 3 ruled out forward compatibility because "one image runs all three planes, so
producers and consumers upgrade together". That premise has not held since #144. The architecture
also claims the opposite: the planes are separate processes so that they can change apart (D-001).
If every change forced them to upgrade in lockstep, that separation would be nominal.

The CloudEvents envelope is closed too. `parse` rejects an event that carries any extension
attribute. CloudEvents defines extensions as optional, with "no defined meaning in this
specification" (spec 1.0.2, "Extension Context Attributes"). An observability stack (#39) could add
one, for example the Distributed Tracing extension's `traceparent`. Under closed reading, that
alone would stop the orchestrator.

Only the platform's OpenLineage facets (#124) have schema identifiers so far: a raw GitHub URL, one
directory per version, never changed once published.

## Decision drivers

- **Validation is governance where data enters** (`CLAUDE.md`: `extra="forbid"` is not relaxed
  for convenience).
- **The planes change independently** (D-001), and the platform's events have readers outside its
  image.
- **Tolerance is a declared rule, not leniency.** RFC 9413 (*Maintaining Robust Protocols*)
  observes that tolerating deviations lets "a flaw … become entrenched as a de facto standard"
  (§4.1). It also distinguishes a designed extension mechanism, which "establishes clear rules for
  the handling of elements like new messages or parameters" (§2.2), from the robustness principle.
- **An event names the exact schema of its data.** CloudEvents' `dataschema` "identifies the schema
  that `data` adheres to. Incompatible changes to the schema SHOULD be reflected by a different
  URI" (spec 1.0.2).
- **Checked offline in CI**, as every other standard here is (ADR 0004).

## Considered options

### Compatibility

1. **Closed everywhere** (the status quo, ADR 0004 decision 3). Rejected. The writer of events and
   records changes first, so every addition breaks a reader. Every later M2 change would then be
   breaking.
2. **Open everywhere** (`extra="ignore"` on every model). Rejected. A misspelled or invented member
   of an ingestion payload would be dropped silently and the reading accepted, which ends
   validation as governance.
3. **Postel's law as usually stated**: "be conservative in what you send, liberal in what you
   accept". Rejected as a formulation, kept as a direction. "Liberal" admits any deviation, and
   RFC 9413 §4.1 documents how accepted deviations decay a protocol. What a reader may tolerate has
   to be named.
4. **Closed where data enters and where the platform writes. Open, by one declared rule, wherever
   one plane reads what another wrote** (chosen).

### Identity

1. **A raw GitHub URL for each published file**, as #124 already does for the OpenLineage facets
   (chosen). It resolves today, without a service and without a registration. Its cost: the
   identifier is bound to the hosting.
2. **`https://w3id.org/edp/schemas/…`**: a permanent identifier, independent of the hosting.
   Rejected for now. It resolves only once the maintainer registers the namespace through a pull
   request to `perma-id/w3id.org` made from their own account. The name is still free (checked
   2026-12-09), and the platform's `edp:` vocabulary namespace waits on the same registration.
3. **`{CATALOG_BASE_URI}/schemas/…`**, served by the catalog. Rejected. It would resolve in every
   deployment, but one schema would have a different identity in each, and the committed files
   would carry `localhost`. A schema belongs to the software, not to a deployment.
4. **No identifier, or one without a version**. Rejected. An event could not name the schema that
   its data was validated against.

## Decision

1. **Two kinds of reader, each at named boundaries.** This refines the maintainer's position in
   three places.
   - **A closed reader** rejects any member its schema does not declare. It is used where data
     enters: the ingestion plane reading an ingestion payload. It is also used where the platform
     writes: every record and event is built from an `extra="forbid"` model before it is persisted
     or published.
   - **An open reader** is used wherever one plane reads what another plane wrote, and wherever
     anything outside the image reads the platform's output. Those readers are:
     - the orchestrator reading `base_data.updated`;
     - the catalog reading stored records (**refinement 1**: the maintainer named internal
       events, and stored records cross planes the same way);
     - the demo, the end-to-end tests, and any external consumer of events.
   - **What an open reader does** (**refinement 2**: tolerance is limited to one rule, not
     "liberal in what you accept"). It ignores the members it does not know, among them CloudEvents
     extension attributes. It validates every member it does know as strictly as the writer did:
     type, requiredness, constraints. It refuses a document whose major version it does not know,
     because a major version is where a known member may change meaning. Anything else is still an
     error.
   - **The domain does not relax.** The models in `domain/` keep `extra="forbid"`. Open reading
     happens at the boundary that deserializes: `adapters/standards/cloudevents.py` for events, and
     the catalog's record reads. It discards unknown members before the strict model validates
     the rest.

2. **The side that changes first decides what breaks** (**refinement 3**, and a correction of the
   premise). The premise was "under strict validation, adding a field is a breaking change for
   every consumer". That holds only for a closed reader that changes after its writer.
   - **Ingestion payload.** The closed reader is the platform, which owns the schema and changes
     first. Adding an optional member is free. Strictness bites on removal and narrowing instead:
     a producer still sending a removed member is rejected.
   - **Events and records.** The writer changes first and the readers are open. Adding an optional
     member is free, and so is removing one, since readers ignore what old documents still carry.
     Widening breaks: an old reader validates a new enum value strictly and rejects it.
   - **The full classification** is the table in [`SPEC.md`](../SPEC.md), "What breaks a reader".
     A removed member's name is retired, never reused.
   - **In a schema registry's terms**, this is the choice of a compatibility mode per schema, made
     by who changes first. The ingestion payload is *backward* compatible: a new reader accepts
     every old document. Events and records are *fully* compatible: a new reader accepts old
     documents, as when retained events are replayed or old versions are served, and an old reader
     accepts new ones. Both hold across every version within a major. CI checks this before merge,
     where a registry would check it when the schema is registered (ADR 0004, decision 3).

3. **Versions: Semantic Versioning 2.0.0, one schema at a time.**
   - MAJOR is a change a reader cannot absorb under decision 2. MINOR is one it can. PATCH changes
     annotations only (`description`, `title`, `examples`), never the set of valid documents.
   - Each schema has its own version, so an event's `dataschema` changes only when that event's
     data changes.
   - A published version is immutable. Any change publishes a new version.
   - Layout: `docs/schemas/edp/{MAJOR-MINOR-PATCH}/{Name}.json`, one directory per version holding
     the schemas at that version, as OpenLineage publishes its facets and as #124 does already. This
     refines ADR 0004's "one directory per version".
   - Each file is self-contained: its `$defs` are bundled, so resolving one identifier yields the
     whole schema.

4. **Identity: `$id` is the file's raw URL on `main`**:
   `https://raw.githubusercontent.com/Thales-Lobo/event-driven-data-product-architecture/main/docs/schemas/edp/{version}/{Name}.json`.
   It resolves to the document it identifies. Decision 3 makes the path immutable, so the URL names
   one document for good.

5. **Every CloudEvent names its data's schema.**
   - `dataschema` is the `$id` of the schema the writer's model exports to.
   - The model is the runtime validator. CI proves that its export is that file, byte for byte, and
     tests validate emitted `data` against the schema it names. That is the precise sense in which
     an event points at "the schema that validated it".
   - An event written before #25 has no `dataschema`. An open reader treats it as version 1-0-0,
     which is defined as the shape events had before #25.
   - Stored records do not name their schema yet. They are all at major version 1. The first major
     change to a record schema must make records name it, or an open reader cannot refuse the new
     major.

6. **What CI checks** (#25):
   - the export of every model equals the file at its declared version;
   - every schema is valid against the JSON Schema 2020-12 metaschema;
   - a published file never changes, and is never removed;
   - each new version of a schema is classified against its predecessor by the table, and its
     number is at least what the table requires. A difference the checker cannot classify counts
     as major.

## Consequences

- Good: a writer can add a member without breaking any running reader. The demo and the tests at
  an older checkout keep working against a newer stack.
- Good: each event is self-describing. Its `dataschema` resolves to the exact schema of its
  `data`, which gives the auditability claim something an auditor can follow.
- Good: the asymmetry is stated once, as a table with a reason for each cell, instead of emerging
  from wherever a model happens to be reused.
- Bad: two read paths to keep apart. A test pins which reader each boundary uses.
- Bad: an open reader drops what it does not know. Until the catalog is upgraded, a member added by
  a newer writer is not published. That is by design: a reader publishes what its version
  understands.
- Bad: the identifier is bound to GitHub's hosting until the `edp` namespace is registered with
  w3id.org. Versions published after a registration can take w3id identifiers. Published versions
  keep theirs, because they are immutable.
- Neutral: record schemas name no version until their first major change (decision 5).

## Confirmation

- Decision 1:
  - `tests/unit/test_cloudevents.py`: `parse` ignores an unknown `data` member and an unknown
    extension attribute; it rejects a known member of the wrong type, and a `dataschema` of another
    schema or of an unknown major version.
  - The ingestion route's tests keep rejecting an unknown payload member (#145).
  - A catalog test reads a record that carries an unknown member.
  - `tests/unit/test_architecture.py` fails if a model in `domain/` loses `extra="forbid"`.
- Decisions 3, 4 and 6: #25's CI check fails on a stale export, an invalid schema, a changed or
  removed published file, an `$id` that is not the file's own URL, or a version number lower than
  the change requires.
- Decision 5: a test validates every emitted event's `data` against the schema its `dataschema`
  names, resolved offline from `docs/schemas/`.

## Amendments

- 2026-12-12 (#187): **Confirmation added, and a disclosure.** Decision 1's confirmation named "the
  ingestion route's tests keep rejecting an unknown payload member (#145)". No such test existed
  until this amendment: the route's only test, from #145, rejected an unknown `update_frequency`
  value, and unknown members were covered only by `extra="forbid"` on every domain model
  (`tests/unit/test_metadata.py`, `tests/unit/test_architecture.py`). The cold-start test of the
  record found this (#173, G-15). `tests/unit/test_ingestion_route.py` now checks it at the route:
  a top-level and a nested undeclared member each answer `422 extra_forbidden`, and neither reaches
  the ingestion service.
