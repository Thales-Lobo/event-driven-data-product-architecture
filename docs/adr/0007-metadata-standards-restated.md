# ADR 0007: A standard for each metadata concern, restated; the descriptors as a DCAT 3 profile

- Date: 2026-12-10
- Status: accepted. Decision 6 is the agent's recommendation under the maintainer's steer of
  2026-12-10, and may be rejected in review.
- Supersedes [ADR 0004](0004-metadata-standards.md) in full. [ADR 0005](0005-schema-compatibility.md)
  stays in force; decision 3 below cites it.
- Implementation: #134 (decision 6); #26 (decision 4); #27 (decision 5). Decisions 1 to 3 are in
  place (#123, #124, #24, #25).

## Context and problem statement

ADR 0004 (2026-12-07) gave each metadata concern one standard. One of its premises stopped holding
two days later.

- **The premise.** Decision 3 ruled out forward compatibility because "one image runs all three
  planes, so producers and consumers upgrade together". That was true when it was written.
- **What invalidated it.** #144 (merged 2026-12-09) made the demo read events from a checkout on
  the host, outside the image, and #147 did the same for the end-to-end tests. Upgrading the image
  no longer upgrades every reader. The architecture also claims the planes can change apart (D-001).
- **How the record handled it.** ADR 0005 superseded that one bullet, and #148 added a note inside
  ADR 0004's body. An edit in place hides when a belief stopped holding. The maintainer's rule
  (2026-12-10) is that an accepted ADR is superseded by a new one and never edited. Only its status
  line changes. This ADR therefore supersedes ADR 0004 as a whole. ADR 0004 stays as the record of
  what was believed on 2026-12-07.

The premise was checked against every decision of ADR 0004:

| ADR 0004 | Rests on "one image, so the planes upgrade together"? | Here |
|---|---|---|
| 1. The four dimensions, provenance, lineage | No | Restated |
| 2. CloudEvents, structured mode | No. It rests on "every consumer is the platform's own", which still holds: the readers outside the image are this repository's scripts and tests | Restated |
| 3. Versioned JSON Schemas, no registry | Its "No forward compatibility" bullet did, and ADR 0005 replaced it. The case against a registry rests on "every producer is in this repository", which still holds | Restated, with ADR 0005 |
| 4. ODPS and ODCS | No | Restated |
| 5. RDF Data Cube | No | Restated |
| 6. The Dublin Core extension | No. Reviewed under the maintainer's steer | **Revised** |

The maintainer's steer for decision 6 (2026-12-10) has three parts:

- Use DCMI Metadata Terms, not the legacy fifteen-element namespace.
- State the profile's relation to DCAT 3, which already builds on DCMI Metadata Terms. Say which
  property comes from where, and define no second vocabulary for a concept DCAT already covers.
- Either claim a Dublin Core application profile in the formal sense and meet that claim, or use a
  weaker name.

## Decision drivers

ADR 0004's drivers still hold:

- the internal model stays canonical, and each standard is a projection of it;
- every standard comes from a recognized authority;
- conformance can be checked offline in CI;
- every projection has a reader.

Decision 6 adds two:

- **Name each concept once.** If a W3C or DCMI vocabulary that DCAT 3 uses already has a term for a
  concept, the platform publishes that term. It does not mint another (D-036).
- **Only claim conformance that a test can check.** Calling the profile something carries a
  definition, and a test must be able to check that definition.

## Considered options

These are the options for what decision 6 claims to be.

1. **A Dublin Core extension**: new descriptor terms in the project's namespace, which is the
   qualification's wording (§1.3). Rejected. Each descriptor already has a term in DCMI Metadata
   Terms, DQV or ODRL. A new term would be a second vocabulary for the same concept.
2. **A Dublin Core Application Profile in the formal sense of the Singapore Framework** (DCMI,
   2008-01-14). Rejected as a claim. Section 3.2 makes a Description Set Profile mandatory, and
   §3.3 defines it as "based on the DCMI Abstract Model". The language for writing one is
   [DC-DSP](https://www.dublincore.org/specifications/dublin-core/dc-dsp/) (2008), and no tool in or
   around this platform reads it. DCMI's current tabular format, DCTAP, lists Description Set
   Profiles under "Background work" and does not claim to be one. Meeting the claim would mean
   writing a DC-DSP document that nothing reads, which fails the "every projection has a reader"
   driver.
3. **A DCAT 3 profile** (chosen). DCAT 3 (W3C Recommendation, 2024-08-22) defines one in §4: "A
   DCAT profile is a specification for a data catalog that adds additional constraints to DCAT",
   and "A data catalog that conforms to the profile also conforms to DCAT". The same section adds
   that this is what "the Dublin Core community would call application profiles". The definition
   is formal, its two halves can be tested, and it names the relation to DCAT that the steer asks
   for.
4. **A weaker name with no formal claim**, such as "a descriptor set". Rejected. It gives up a
   claim that the platform can meet and check.

## Decision

The decisions keep ADR 0004's numbers, so decision N of either ADR names the same concern. ADR 0004
holds the reasoning for decisions 1 to 5. That reasoning still stands: the review above found
nothing in it that rests on the invalidated premise.

| Concern | Standard | State |
|---|---|---|
| Technical, operational, business, governance | DCAT 3, DCMI Metadata Terms, DQV, SKOS, ODRL; schema.org for web search | done (D-013) |
| Provenance and lineage | W3C PROV-O with ProvONE types; OpenLineage for lineage tools | done (#123, #124) |
| Control-plane events | CloudEvents 1.0.2, Kafka protocol binding, structured content mode | done (#24) |
| Record and event shapes | JSON Schema 2020-12, versioned in the repository; no runtime registry | done (#25, ADR 0005) |
| Product contracts | Bitol ODPS for the product and its ports, ODCS for each port's contract | #26 |
| Statistical description | W3C RDF Data Cube, with the SDMX content-oriented concepts | #27 |
| API discovery | OpenAPI (§4.8) | done |
| Completeness, validity, usage restrictions | A DCAT 3 profile, its constraints in DCTAP | #134 |

1. **The four dimensions, provenance and lineage keep their mapping.**
   [`METADATA_STANDARDS.md`](../METADATA_STANDARDS.md) gives each field's term, and #123 and #124
   check those terms. The operational dimension has no standard that covers it. Its fields map
   where a term exists. Where none exists, they fall back to `edp:`, which is now declared and
   resolvable (ADR 0006).
2. **Control-plane events are CloudEvents in structured mode.** Each event's `id` is derived from
   the version's key, and its `data` is thin. The Kafka key stays the entity id. The event types
   are under the project's prefix (ADR 0006).
3. **Validation uses versioned JSON Schemas, and no schema registry runs.** The Pydantic models
   validate in the process that writes. Their JSON Schema exports are immutable once published,
   and CI checks them. ADR 0005 states the compatibility rules: closed where data enters, open
   between planes. Revisit the no-registry decision when a producer outside this repository
   publishes to the control plane.
4. **The product contract uses ODPS and ODCS**, validated offline against the pinned Bitol schemas
   (#26).
5. **The statistical description uses RDF Data Cube with SDMX concepts.** It publishes no SDMX
   messages and does not adopt DDI (#27).
6. **The qualification's three descriptors are a DCAT 3 profile.** The profile mints no property
   and no class.
   - **What it claims.** It adds constraints to DCAT 3 (§4), so every record that conforms to it
     also conforms to DCAT. It is not an extension, because it adds no term to Dublin Core. It does
     not claim to be a Singapore Framework DCAP, since it has no DC-DSP. It is still documented by
     that framework's five components, because those are what a reader of an application profile
     looks for:
     - functional requirements: §1.3 and §2.5 of the qualification, and the three descriptor
       families of Silva et al. (2024);
     - domain model: DCAT 3's, with DQV for quality and ODRL for policies. The profile defines no
       class;
     - the constraints, in DCTAP (a DCMI Community Specification, 2023);
     - usage guidelines;
     - encoding guidelines: JSON-LD, with the catalog's context.
   - **DCMI Metadata Terms only.** Every Dublin Core property comes from
     `http://purl.org/dc/terms/`. The fifteen-element namespace, `http://purl.org/dc/elements/1.1/`,
     appears nowhere. The code has always used `dct:` (`namespaces.DCT`), so this changes no
     published triple. It is now a rule, and a test enforces it.
   - **Where each property comes from:**

     | Descriptor | Property | Vocabulary | In DCAT 3 | What the profile adds |
     |---|---|---|---|---|
     | Completeness | `dqv:hasQualityMeasurement` | DQV (W3C Note) | §14 refers quality to DQV | One `dqv:QualityMeasurement` per version, of the metric `edp:completenessMetric` |
     | Validity | `dct:valid` | DCMI Metadata Terms | not used | Exactly one: an ISO 8601 interval |
     | Usage restrictions | `dct:accessRights` | DCMI Metadata Terms | on `dcat:Resource` | Exactly one, from the EU access-right table |
     | Usage restrictions | `odrl:hasPolicy` | ODRL 2.2 (W3C Recommendation) | on `dcat:Resource`; §9 | Exactly one `odrl:Set` |
     | Usage restrictions | `dct:license` | DCMI Metadata Terms | on `dcat:Resource`; §9 | At most one, and only when governance declares a licence |

   - **Completeness** is a DQV measurement in the dimension `ldqd:completeness` ("the degree to
     which all required information is present"). It is computed, never declared. For a product it
     is the share of its definition's dependencies that its lineage covers. For Base Data it is the
     share of the observation's required fields that are present. Its metric, `edp:completenessMetric`,
     is the profile's one minted individual: a `dqv:Metric` with `dqv:inDimension ldqd:completeness`.
     DQV leaves metrics to whoever publishes them, and `ldqd` defines dimensions, not metrics. Today
     the value is 1 by construction (ADR 0004 gives the reason). Publishing it lets a consumer check
     an invariant the platform enforces.
     - **Precondition.** A measurement of an immutable version must not change. A product's value
       reads its definition, which is one unversioned row per product. It is fixed only because a
       definition is inserted once and never updated: `api/seed.py` inserts it only when absent,
       and nothing else writes one. The PROV plan's input ports already rest on the same
       precondition.
     - **When it stops holding.** #31, which loads definitions from YAML, makes them changeable.
       Before it lands, definitions must be versioned, and each product version must record the
       definition it was computed under.
   - **Validity** is `dct:valid`, the interval during which a version is current. It is distinct
     from `dct:temporal`, which the catalog already publishes as the reference period the data
     describes.
     - Its value is a literal: an ISO 8601 interval `start/end`. DCMI says of `dct:date`, which
       `dct:valid` refines, that "Either the start or end date may be missing".
     - The start is `last_refresh`.
     - The end is one period of `dct:accrualPeriodicity` later: `DAILY`, `WEEKLY`, `MONTHLY`,
       `QUARTERLY` or `ANNUAL`.
     - For `AS_NEEDED`, `CONT` and `IRREG` there is no period to add, so the end is missing and the
       version is current until it is replaced. ADR 0004 and #134 had no interval in this case. An
       interval with a missing end makes the property mandatory, so a record without one is always
       a defect.
     - A product's end is the earliest end among its own and those of the input versions its
       lineage names. An input with no end does not count. An indicator is current only while all
       its inputs are.
   - **Usage restrictions** use terms the catalog already publishes: `dct:accessRights` and the
     ODRL policy. Unlike the paper's free-text *Limitações*, both are something a consumer can act
     on.
     - `dct:license` is profiled as optional. The governance metadata declares no licence today,
       and the platform does not invent one.
     - The policy's declared name moves from `edp:accessControl` to `dct:identifier`, so that
       nothing inside a profiled structure is the platform's own term.
     - `edp:accessControl` keeps only one role: the context's mapping of the record's own
       `access_control` field.
   - **Published where.** The DCTAP is at `docs/schemas/profile/<version>/`, served under the
     namespace's `schemas/` path (ADR 0006). The usage guidelines are in one document that links
     to it. A change to the profile is a new version, and a published version never changes.
   - **Not adopted:** a `dct:conformsTo` on every record naming the profile. Nothing would read the
     declaration.
   - **Scope and evaluation.** As in ADR 0004, the paper's other 26 elements are out of scope, and
     six of them are already published under DCAT or DCMI terms. The evaluation of the three
     descriptors, contribution 2, is the dissertation's (M6), against DQ, AU and IN.

## Consequences

- Good: the record shows what was believed on 2026-12-07, what stopped holding on 2026-12-09, and
  what replaced it. Nothing was rewritten.
- Good: contribution 2 claims something with a W3C definition and a test, without stretching a
  DCMI framework whose mandatory part nothing here reads.
- Good: the profile publishes no term for a concept that DCAT 3, DCMI Metadata Terms, DQV or ODRL
  already name.
- Bad: the qualification's "Dublin Core extension" becomes "a DCAT 3 profile", and the dissertation
  has to explain why (D-037).
- Bad: the profile adds a published artifact, versioned like the schemas, and a pinned vocabulary
  (`ldqd`) for the term check.
- Bad: completeness reads 1 everywhere until a source delivers many rows (M3, #35).

## Confirmation

- Decisions 1 to 5: the checks named in ADR 0004's Confirmation, which are in place for 1 to 3.
  ADR 0005's checks also apply to decision 3.
- Decision 6, all in #134:
  - **The profile holds.** A test reads the DCTAP and fails when a published document lacks a
    profiled property, breaks its cardinality, or has a value outside its constraint.
  - **It mints nothing.** The same test fails when a profiled property is outside DCMI Metadata
    Terms, DQV and ODRL, or in `http://purl.org/dc/elements/1.1/`.
  - **Every term is defined.** #123's term check, with `ldqd` pinned, fails on a term that is not
    defined in its vocabulary.
  - **The metric is declared.** `tests/unit/test_vocabulary.py` fails unless
    `edp:completenessMetric` is declared as a `dqv:Metric` in `ldqd:completeness`.
  - **A published profile never changes.** The `schemas` job fails when a file under
    `docs/schemas/profile/` that is already on `main` changes.
  - **Definitions stay insert-only.** A test fails when code other than the seed's insert-if-absent
    writes a product definition.
