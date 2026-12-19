# Metadata standards

**Question:** how does the platform's metadata model map onto established standards, and where does
it deliberately not? **Reader:** anyone judging the platform's interoperability: a harvester or
catalog author, a reviewer, the committee. It is source material for the dissertation's standards
section (Ch. 4). The decisions behind it are D-013, D-014, [ADR 0003](adr/0003-reference-periods.md)
and [ADR 0007](adr/0007-metadata-standards-restated.md), which assigns a standard to each concern.
What is still to be built is in [What comes next](#what-comes-next).

## The stance: standards at the edge

The internal model is built for computational governance: Pydantic models with `extra="forbid"`,
immutable versions, lineage pinned to exact upstream versions. No standard covers all of it, and
storing RDF instead would give up JSONB queries and the strict validation that is the contribution.
So the model is never reshaped for a standard. Standards are **projections**, computed at the
publication boundary (`src/datamesh/adapters/standards/`) from the same persisted record, so two
projections of one version cannot disagree.

- **What stayed out of `domain/`.** It imports no standard and names none. The first projections changed
  nothing in it (D-013).
- **What did not.** Two closed sets of codes were added to it later with an external list in view: the
  update frequencies (D-032) and the laws (D-045). Their mappings to the list stay at the boundary.
- **What is specific to a sector or a country** is in these projections, so another deployment replaces it
  here. The EU authority tables and the LGPD's identifier are examples. The architecture is general
  ([`ARCHITECTURE.md`](ARCHITECTURE.md#scope-what-is-general-and-what-is-specific)).
- **DCAT-AP is followed in places, not adopted.** It is the European profile for public-sector catalogs.
  The catalog takes some of its choices, and claims no conformance to it.

There are two kinds of projection, for two kinds of consumer:

| Projection | What a consumer gets | For |
|---|---|---|
| **Annotation** (`?profile=jsonld` on any native endpoint) | The native JSON, unchanged, plus `@context`, `@id` and `@type` | Showing that the existing document already *is* RDF once its keys are declared |
| **Idiomatic documents** (`/dcat`, `/prov`, `/schema-org`, `/openlineage`, `/definition`) | Each standard's own shapes | Tools that expect them: data portals, PROV reasoners, search engines, lineage servers |

The annotation drops no key and invents no IRI:

- **Every key is declared.** The context (`GET /context.jsonld`) declares every key a native payload can
  carry. A key it did not declare would be dropped silently by any JSON-LD processor (#107).
- **Every code is the concept DCAT publishes.** The update frequency, the sensitivity level, the laws and
  the business domain expand to the same IRIs as in `/dcat` (#198). A domain is free text, so it expands
  under this catalog's `themes/`, whatever it is called.
- **Two codes share a concept.** `internal` and `restricted` are both `NON_PUBLIC` (see the table below),
  so RDF does not tell them apart. The JSON still does.
- **Five members still state text** where `/dcat` states a resource or another type: `owner_domain`,
  `storage_format`, `schema_version`, `reference_period` and `version` (#221).

`tests/unit/test_jsonld_context.py` checks all four, with two processors: rdflib and PyLD, which follows
the JSON-LD 1.1 algorithms.

```bash
curl -s 'http://localhost:8001/data-products/monthly_gdp?profile=jsonld' | jq 'keys'
# the native keys, plus exactly "@context", "@id" and "@type"
```

## Which standard covers which dimension

No single standard covers the four metadata dimensions. That is a finding, not a gap in the work:
each dimension has a natural home, and *operational* metadata has none.

| Field | Standard term | Note |
|---|---|---|
| **Technical** | | DCAT 3 and Dublin Core |
| `source_system` | `dct:source` | |
| `storage_format` | `dcat:mediaType` | An IANA media-type IRI, so "csv" from two catalogs is provably the same thing |
| `schema_version` | `dct:conformsTo` | |
| `compression` | `edp:compression` | |
| **Operational** | | **The partial gap** |
| `update_frequency` | `dct:accrualPeriodicity` | Declared by the source's producer, from a closed set (#133). Each value is a concept of the EU Frequency authority table; `on_demand` is `AS_NEEDED`, "updated as deemed necessary". The platform defines no frequency of its own. A value outside the set is refused at ingestion, never published as a term nobody defined |
| `last_refresh` | `dct:modified` | |
| `last_refresh` and `update_frequency` | `dct:valid` | When the version is current: an ISO 8601 interval from the refresh to one update period later. A product's interval ends no later than its earliest-ending input's. The end is missing when the frequency has no period (`AS_NEEDED`, `CONT`, `IRREG`), as DCMI allows, and a product computed from an input already out of date has an interval that ends as it starts (ADR 0007) |
| Completeness, computed | `dqv:hasQualityMeasurement` | A `dqv:QualityMeasurement` of `edp:completenessMetric`, in the dimension `ldqd:completeness`. For a product, it is the share of its definition's dependencies that its lineage covers; for Base Data, the share of its observation's required fields. It is never declared, and is 1 by construction until a source delivers many rows (ADR 0007) |
| `data_quality_score` | `dqv:hasQualityMeasurement` | A `dqv:QualityMeasurement` of the metric `edp:dataQualityScoreMetric` |
| `quality_status` | `edp:qualityStatus` | No standard term |
| **Business** | | Dublin Core and DCAT |
| `description` | `dct:description` | |
| `semantic_tags` | `dcat:keyword` | |
| `domain` | `dcat:theme` | A `skos:Concept` with a URI, not a string: two catalogs can align concepts, never free text |
| **Governance** | | DCAT-AP's choices, and ODRL |
| `owner_domain` | `dct:publisher` | An agent URI per owning domain |
| `sensitivity_level` | `dct:accessRights` | The EU Access Right table. `internal` and `restricted` both map to `NON_PUBLIC`: the table's `RESTRICTED` means "available under conditions", which an internal flag does not assert |
| `access_control` | `odrl:hasPolicy` | An `odrl:Set` granting `odrl:read`, whose `dct:identifier` is the declared policy name. In the context, the record's own field is `edp:accessControl` (ADR 0007) |
| `applicable_laws` | `dpv:hasApplicableLaw` | Which laws bind the version, never that they are met (ADR 0010). Listing 4.2's `compliance_tags`, renamed for what it asserts. Required, from a closed set: `lgpd` is the LGPD's LexML URN (`urn:lex:br:federal:lei:2018-08-14;13709`), described in the scheme `edp:applicableLaws` as a `dpv:Law` in Brazil, since DPV has no Brazilian law; `not_applicable` is `dpv:NotApplicable`, the explicit declaration that none applies, and excludes any law |
| `laws_not_inherited` | `dpv:hasApplicability` | A product inherits its inputs' laws, and this says which one stops at it and why (ADR 0011). In DCAT, each is a `dpv:NotApplicable` whose `dct:subject` is the law and whose `dpv:hasJustification` holds the reason. The annotated record has the law and the reason, without those two types, because a context maps keys and adds nothing. Each lineage entry also repeats its input's `applicable_laws` |
| **Provenance** (Base Data) | | W3C PROV-O |
| `extraction_timestamp` | `prov:generatedAtTime` | |
| `raw_data_pointer` | `prov:atLocation` | |
| `reference_period` | `dct:temporal` | The month the value describes (ADR 0003) |
| **Lineage** (Data Products) | | W3C PROV-O and OpenLineage |
| `composition_lineage` | `prov:qualifiedUsage` | One `prov:Usage` per entry: the exact upstream version (`prov:entity`) and when it was read (`prov:atTime`); the only PROV construct that can say both |
| `rule_id`, `rule_version` | `prov:hadPlan` | Through `prov:qualifiedAssociation`: the activity follows a versioned `prov:Plan` |
| `triggered_by`, `triggered_by_version` | `prov:wasStartedBy` | The `base_data.updated` message, as an entity of its own |

Terms in `edp:` are the platform's own, declared in the same context. Minting terms where no
standard fits is how standards profiles work: DCAT-AP does the same. Every `edp:` property and class
is listed once, as a class or a property (`adapters/standards/namespaces.py`), so a misspelling
cannot mint a new one. `edp:` is the local prefix of
`https://w3id.org/event-driven-data-product-architecture/vocab#`, under the project's permanent
identifier: the dissertation's title and the repository's name (ADR 0006). It resolves once the
maintainer registers it at w3id.org (#155), to [`vocab.ttl`](vocab.ttl) on GitHub Pages: every term
with its kind and definition, generated from those constants (`scripts/export_vocabulary.py`) and
checked by the unit suite, so the document cannot drift from the code that mints the IRIs.

**The rule at work: naming the LGPD.** A term is coined only where no authority has one (ADR 0007,
decision 6). The catalog needs an identifier for the Lei Geral de Proteção de Dados, and the Data
Privacy Vocabulary, which names the laws of other jurisdictions, has no Brazilian one. The easy step
was `edp:LGPD`. The rule asks first who names Brazilian laws, and LexML Brasil does: it issues
`urn:lex:br:federal:lei:2018-08-14;13709`, which resolves to the law's page. The gap was in one
vocabulary, not in the world. The platform uses the URN, describes it as a `dpv:Law` in Brazil, and
coins only the scheme that lists the laws it accepts (ADR 0010).

## Identity

A standard can only describe what has a URI. Every catalog, asset, period, version, run, plan,
agent and event has one, under `CATALOG_BASE_URI` (`adapters/standards/identity.py`):

| Resource | URI |
|---|---|
| An asset (a series) | `{base}/{base-data or data-products}/{id}` |
| One reference period | `…/{id}/periods/{P}` |
| One immutable version | `…/{id}/periods/{P}/versions/{v}` |
| The run that produced it | `{base}/runs/{ingestion or recalculation}/{id}/{P}/{v}` |
| A control-plane message, and the event that started a run | `{base}/events/{type}/{id}/{P}/{v}` |
| A versioned business rule | `{base}/plans/{rule_id}/{rule_version}` |
| A platform service or domain | `{base}/agents/{slug}` |

A version is keyed `(id, reference_period, version)`: the version counts the revisions of one
month (ADR 0003). January and February each have a v1, so every identifier carries the period.

Run identifiers are **derived, never random** (D-014). A run's URI is a pure function of the
version's key, and its OpenLineage `runId` is the UUIDv5 of that URI. One execution therefore has
the same identity in PROV-O and in OpenLineage by construction, not through a lookup table, and
re-emitting lineage for an existing version is idempotent.

## Versions and periods: DCAT 3

DCAT 3 is used instead of DCAT 2 for `dcat:DatasetSeries` and its versioning terms, which model the
key exactly. Each asset is published at three levels:

| Level | DCAT shape | Links |
|---|---|---|
| The asset | `dcat:DatasetSeries` | `dcat:seriesMember` (each period), `dcat:first`, `dcat:last` |
| A period | `dcat:Dataset` with `dct:temporal` | `dcat:inSeries`, `dcat:hasVersion` (each revision), `dcat:hasCurrentVersion` |
| A revision | `dcat:Dataset`, immutable | `dct:isVersionOf` its period, `dcat:previousVersion` the revision before it in the same period |

A retroactive correction of January is January's next revision, whatever has happened to February
since. "The value of GDP for 2026-01, revision 2" is a citation that resolves to one document, now
and later. The whole catalog is one `dcat:Catalog` at `GET /catalog`, for harvesters.

## Provenance: what should run, and what did

The platform separates the two halves of provenance structurally, before any standard names them:

| | Prospective: what *should* happen | Retrospective: what *did* happen, once |
|---|---|---|
| In the platform | `data_product_definition`: inputs, rule id and version | Each `data_product` row and its lineage |
| W3C PROV-O | `prov:Plan` | `prov:Activity` that generated a `prov:Entity` |
| ProvONE | `provone:Program`, with its inputs as `provone:Port`s | `provone:Execution` |
| OpenLineage | `Job` | `Run` |

The definition is not documentation: the orchestrator reads it to decide what to recompute. The
qualification's rule that "metadata stores the rule id and version, never the formula" is exactly
PROV's Plan.

Three PROV constructs carry the traceability argument:

- **`prov:qualifiedUsage`**: which exact input version was read, and when.
- **`prov:hadPlan`**: under which versioned rule.
- **`prov:wasStartedBy`**: which event started the run. The `base_data.updated` message is a
  `prov:Entity` (`edp:ControlPlaneEvent`) derived from the Base Data version it announced. The
  graph therefore records not only what a value was computed *from*, but what caused it to be
  computed *at all*, which a lineage scanner harvesting a batch pipeline cannot express.

A product version is `prov:wasRevisionOf` the previous revision of the same period. ProvONE is
emitted as types *on top of* PROV-O, so a consumer that ignores ProvONE still reads valid PROV. Each
document is a `prov:Bundle`, and the version it describes `prov:has_provenance` it (PROV-AQ), the
same link every input of a product carries to its own bundle.

## Operational lineage: OpenLineage

PROV-O and OpenLineage describe the same executions, for different readers. PROV-O is the W3C
Recommendation, and it can say things OpenLineage cannot (a plan; the qualified usage of an exact
version). OpenLineage is what lineage tooling reads: Marquez, DataHub, OpenMetadata, and the
integrations of Airflow, dbt and Spark.

Ingestion and recalculation each post a `RunEvent` (spec 2-0-2), `START` then `COMPLETE`, after the
data is committed and the event published. Emission is fail-open: lineage describes the data path
and must never break it. Datasets carry their period-qualified version (`datasetVersion` = `{P}/v{v}`)
and a facet pointing back to their PROV document. `GET /data-products/{id}/openlineage` returns the
same `RunEvent` the orchestrator posted.

Every facet's `_schemaURL` points to its definition (`…/X.json#/$defs/X`), as the spec asks. The
standard facets are at their first version, 1-0-0, except `JobTypeJobFacet`, which starts at 2-0-2.
The platform's three facets (`datamesh_asset` on a dataset, `datamesh_trigger` on a run,
`datamesh_rule` on a job) have their schemas in
[`docs/schemas/openlineage/1-0-0/`](schemas/openlineage/1-0-0/), served from this repository. A
published version is never changed: a changed facet gets a new version directory.

## Control-plane messages: CloudEvents

The Kafka messages are CloudEvents 1.0.2 in the Kafka binding's structured mode (ADR 0007,
decision 2). Each message is one JSON document (`application/cloudevents+json`), so one schema
validation covers it, and a copy of it outside its topic keeps its envelope.

| Attribute | Value |
|---|---|
| `id` | The event's URI, derived from the key of the version announced. It is also the entity a recalculation `prov:wasStartedBy`, so the message and the trigger in the provenance graph are one resource. A re-sent notification of one version keeps its id, and CloudEvents lets a consumer treat it as a duplicate |
| `source` | The service that wrote it: `{base}/agents/ingestion-service` or `{base}/agents/orchestrator` |
| `type` | `org.w3id.event-driven-data-product-architecture.base_data.updated` or `org.w3id.event-driven-data-product-architecture.data_product.recalculated`: the reverse-DNS prefix the specification recommends, derived from the project's namespace (ADR 0006) |
| `subject` | The URI of the version announced, which the catalog serves: the event says where its value is |
| `time` | When the version was written |
| `dataschema` | The `$id` of the JSON Schema of `data` at the version written, which resolves to that schema in this repository (ADR 0005) |
| `partitionkey` | The entity id, which is also the record's Kafka key (the Partitioning extension) |
| `data` | The version's key and nothing else (D-029) |

The domain events know nothing of the envelope: `adapters/standards/cloudevents.py` wraps them for
the producer and unwraps them for every reader. Reading is open (ADR 0005): an attribute or a data
member the reader does not know, such as a CloudEvents extension, is discarded; what it knows is
validated as strictly as it was written; a `dataschema` of another schema or of a major version
it does not know is refused, and so is anything that is not a CloudEvent as the platform writes
it, an event written before the envelope included. An event written before `dataschema` existed
is at version 1.0.0.

## Statistics: the RDF Data Cube

`GET /data-products/{id}/cube` publishes each product as a W3C RDF Data Cube `qb:DataSet`, the
view a statistical reader expects ([ADR 0009](adr/0009-statistical-description-current-revision.md),
D-042). It is a `dcat:Distribution` of the product's DCAT series, with `dct:conformsTo` the
Recommendation, so it never restates the series' periods as a second catalog entry. No SDMX
message format is published and DDI is not adopted
([ADR 0007](adr/0007-metadata-standards-restated.md), decision 5).

| Element | Term | Note |
|---|---|---|
| The structure | `qb:DataStructureDefinition` | One dimension and one measure, both SDMX-RDF terms used directly: nothing is minted |
| The period | `sdmx-dimension:refPeriod` | An `xsd:gYearMonth` literal, which the period key already is |
| The value | `sdmx-measure:obsValue` | An `xsd:double` |
| One observation per period | `qb:Observation` | Valued by the period's current revision, the one DCAT marks `dcat:hasCurrentVersion`. Earlier revisions are not observations: they stay at DCAT's revision level |
| The revision behind each value | `prov:wasDerivedFrom` | The immutable version's URI, which resolves on the catalog. A cube downloaded today still names its sources after a revision lands |
| The unit of measure | none yet | Published as `sdmx-attribute:unitMeasure` once a product definition can declare one (#176) |

The cube is latest-wins, like a statistical agency's published series. That is safe only because
each observation names the version it shows, and a test resolves every one of them.

## Data contracts: ODCS

`GET /base-data/{id}/odcs` and `GET /data-products/{id}/odcs` publish each asset's data contract in
Bitol's Open Data Contract Standard v3.2.0 ([ADR 0007](adr/0007-metadata-standards-restated.md),
decision 4; D-055). It states what every version of the asset promises, so an asset has one
contract, not one per version. It is read from the latest version, as the DCAT series is.

| Member | From | Note |
|---|---|---|
| `id` | the contract's own URL | So a port that names it can be followed to it, and two catalogs never share an id |
| `version` | `CONTRACT_VERSION` in `odcs.py` | The version of the promise, under Semantic Versioning. A new version of the asset leaves it unchanged |
| `schema` | the shape of a served version | `reference_period` and `version` are the key, in that order, and the period's pattern is the domain's own. `value` is a number |
| `domain`, `description.purpose`, `tags` | `business` | |
| `team.name` | `owner_domain` | |
| `slaProperties`: `frequency` | `update_frequency` | The EU Frequency concept, the IRI DCAT publishes as `dct:accrualPeriodicity` |
| `authoritativeDefinitions`: `canonicalUrl` | the asset's DCAT series | Where its usage and limitations are stated |

**Usage and limitations are not restated.** Access rights, applicable laws and validity can differ
between versions, and DCAT states them for each version. A contract that repeated them would state
the same fact twice, and only the latest version's. It names the DCAT description instead.

**No quality rules.** ODCS can state quality checks by dimension. The platform's quality score is a
constant (threat C3, #35), so a contract would promise a check that nothing runs.

## Data products: ODPS

`GET /data-products/{id}/odps` publishes each product in Bitol's Open Data Product Standard v1.1.0
(ADR 0007, decision 4; D-056). It is built from the product's definition, the record the orchestrator
executes, so it describes what runs and exists before the product is first computed.

| Member | From | Note |
|---|---|---|
| `id` | the document's own URL | |
| `inputPorts` | `dependencies` | One port per declared input. Its `contractId` is that input's ODCS contract id, the URL the catalog serves it at |
| `outputPorts` | the product | One port, the product's versions, governed by the product's own contract |
| `domain`, `description.purpose`, `tags`, `team.name` | the definition's `business` and `owner_domain` | Read openly, as another plane's output is (ADR 0005). A definition names no schema yet (#176) |
| `authoritativeDefinitions` | the series and the plan | `canonicalUrl` is the DCAT series; `transformationImplementation` is `/definition`, the versioned rule as a `prov:Plan` |
| `version` | none | Nothing versions a definition until #31, so none is invented |

**The dependency map.** Following each input port's `contractId` reaches the contract of what the
product consumes, and a test follows every one on the catalog. This is §4.8's map of dependencies in a
standard form. Products depend only on Base Data until #38, so no product-to-product edge exists yet.

## Web discovery: schema.org

`/schema-org` publishes each asset as a schema.org `Dataset`, which web search indexes and DCAT is
not: `variableMeasured` carries the value, `isAccessibleForFree` follows `sensitivity_level`.

## Where the platform deliberately does not follow a standard

1. **Persistence.** RDF is a publication format here, never the stored form (see the stance above).
2. **The four-dimension taxonomy.** No standard treats *operational* metadata as a dimension of its
   own. Its fields map where a term exists and fall back to `edp:` where none does.

## Record and event shapes: JSON Schema

Each model that crosses a boundary (the ingestion payload, the stored metadata of both kinds of
asset, and the `data` of both events) is published as a JSON Schema 2020-12 document in
[`schemas/edp/`](schemas/edp/). The platform is the registry: no registry service runs
([ADR 0007](adr/0007-metadata-standards-restated.md), decision 3). A registry service (Confluent
Schema Registry, Apicurio) coordinates producers deployed independently. Here every producer is
in this repository, so CI runs the compatibility check before merge, and a registry would cost
two things for nothing in return: another container on the write path, whose outage would stop
ingestion; and, in Confluent's wire format, a magic byte and a schema id before every value, so a
value would no longer be a JSON document. The decision is revisited when a producer outside this
repository publishes to the control plane, which no interface allows yet (D-039). Each schema is
versioned on its own, never changed once published, and identified by its own URL. Which change
needs which version, and which reader each schema has, is normative in [`SPEC.md`](SPEC.md)
(ADR 0005), and what a schema does not express is listed there too (D-041).

## The standards, and how far each is trusted

| Standard | Status | Role here |
|---|---|---|
| [DCAT 3](https://www.w3.org/TR/vocab-dcat-3/) | W3C Recommendation (2024) | The backbone: catalog, series, periods, revisions |
| [Dublin Core terms](https://www.dublincore.org/specifications/dublin-core/dcmi-terms/) | ISO 15836 | Vocabulary inside DCAT, never on its own |
| [JSON-LD 1.1](https://www.w3.org/TR/json-ld11/) | W3C Recommendation | The mechanism every document uses, not a vocabulary |
| [W3C PROV-O](https://www.w3.org/TR/prov-o/) | W3C Recommendation | Semantic provenance |
| [OpenLineage](https://openlineage.io/) | LF AI & Data project | Operational lineage, for existing tools |
| [CloudEvents](https://github.com/cloudevents/spec/tree/v1.0.2) | CNCF specification | The envelope of the control-plane messages |
| [JSON Schema 2020-12](https://json-schema.org/specification) | JSON Schema project (OpenJS Foundation), published as IETF Internet-Drafts | The shape of every record, payload and event `data` |
| [schema.org](https://schema.org/Dataset) | De facto | Web discovery |
| [RDF Data Cube](https://www.w3.org/TR/vocab-data-cube/) | W3C Recommendation (2014) | Each product's series as statistics |
| [SDMX-RDF content-oriented concepts](https://github.com/UKGovLD/publishing-statistical-data) | The SDMX guidelines' concepts, as RDF published with the Data Cube work | The period and the value of each observation |
| [ODRL](https://www.w3.org/TR/odrl-model/) | W3C Recommendation | Access policy, as DCAT-AP uses it |
| [Data Privacy Vocabulary 2.3](https://w3id.org/dpv) | W3C Community Group Final Report (2026): published at W3C, "not a W3C Standard nor … on the W3C Standards Track" | Which laws apply to a version, "none" included, and Brazil as a jurisdiction (ADR 0010) |
| [LexML Brasil URNs](https://www.lexml.gov.br/) | Brazil's public network of legislative and legal information | The LGPD's identifier, which DPV lacks |
| [ProvONE](https://github.com/DataONEorg/sem-prov-ontologies/tree/main/provenance/ProvONE) | DataONE, never standardized | Its prospective/retrospective model is adopted; its classes are an optional layer on PROV-O |
| [DQV](https://www.w3.org/TR/vocab-dqv/) | W3C **Note** | The weakest link; used because DCAT-AP uses it |
| [DQV dimensions (`ldqd`)](https://www.w3.org/2016/05/ldqd) | Published with the DQV Note, from Zaveri et al. (2016) | The completeness dimension; DQV names dimensions through it and leaves metrics to their publishers |

## How the claims are checked

| Claim | Evidence |
|---|---|
| Every published document is valid RDF, and the auditor's question has an answer | `uv run python scripts/validate_standards.py`, with the stack up: an independent parser (rdflib) reads every kind of document, then a SPARQL query over a product's PROV document answers which input versions were read, when, under which rule, and started by which event |
| The annotation drops no key, and its codes are the concepts `/dcat` publishes | `tests/unit/test_jsonld_context.py`, read by rdflib and by PyLD |
| Identifiers are derived and period-qualified | `tests/unit/test_identity.py` |
| Every projection keeps a version inside its own period | `tests/unit/test_projections.py` |
| Every predicate and class published is a term its vocabulary defines; no key is dropped by a JSON-LD processor; every statement is in the default graph | `tests/unit/test_projections.py`, offline, against the terms of each vocabulary's published RDF, pinned in `tests/unit/vocabularies/` by `scripts/pin_vocabularies.py` (with the source URL and its SHA-256), and `edp:` against `EDP_CLASSES` and `EDP_PROPERTIES` (#123). A term is checked as what it is: a property used as a class fails, as does a literal whose datatype XSD does not define |
| Every IRI published as a value in a pinned vocabulary's namespace is a term that vocabulary describes (`ldqd:completeness`, `odrl:read`), and the completeness metric's dimension is one `ldqd` describes | `tests/unit/test_projections.py` and `tests/unit/test_vocabulary.py`, against the same pins |
| Each product's cube is a well-formed RDF Data Cube, a revised period is one observation at its current revision, and each observation's source resolves to the revision whose value it carries | `tests/unit/test_datacube.py` runs the Recommendation's own integrity constraints (IC-1 to IC-19, as SPARQL ASK queries, after its normalization algorithm) with the SDMX-RDF vocabulary, both pinned in `tests/unit/data_cube/` by `scripts/pin_data_cube.py` (with each source's SHA-256). Of the nineteen, **seven are verified by a negative control and twelve are vacuously satisfied**, because the cube has no slices, no measure dimension, no code lists and no component marked required or optional ([`TESTING.md`](TESTING.md#conformance-is-reported-in-two-categories)). IC-0 is checked on each literal's lexical form, and IC-20 and IC-21 are templates for code lists the cube does not use. `tests/integration/test_catalog_routes.py` dereferences every observation's source (#27) |
| A product is under every law its inputs are under, except those it gives a reason for; the model and the published schema give the same verdict on every combination of two inputs, a product and its reasons; a law on a new input version reaches the product through its event; and the catalog states which law stops and why | `tests/unit/test_law_propagation.py`, `tests/unit/test_metadata.py`, `tests/unit/test_json_schema.py`, `tests/unit/test_projections.py` (one SPARQL query over the published document), `tests/integration/test_write_path.py` (ADR 0011, #200) |
| Every version declares the laws that apply to it, from one closed set, with "none" declared and exclusive; the model and the published schema reject the same undeclared laws; each code is published as one IRI, in DCAT and in the annotated record; the scheme lists exactly those IRIs; and every DPV term used is one DPV 2.3 describes | `tests/unit/test_metadata.py`, `tests/unit/test_json_schema.py` (a JSON Schema validator over the published 2.0.0 file), `tests/unit/test_projections.py`, `tests/unit/test_jsonld_context.py`, `tests/unit/test_vocabulary.py`, against DPV 2.3 and its locations pinned in `tests/unit/vocabularies/` (ADR 0010, #177) |
| A product version's completeness cannot change: product definitions are insert-only until #31 versions them | `tests/unit/test_definitions.py` |
| Every version the catalog publishes conforms to the DCAT 3 profile of completeness, validity and usage restrictions ([`PROFILE.md`](PROFILE.md)), which mints no property | `tests/unit/test_profile.py`, against the profile's DCTAP table |
| Every asset's data contract is a valid ODCS v3.2.0 document, served at the URL its `id` names; it keys a version by its period and its revision with the domain's own pattern, does not change when the asset gets a new version, and leaves usage to the DCAT description it names | `tests/unit/test_contracts.py`, offline, against Bitol's schema pinned in `tests/unit/bitol_schemas/` by `scripts/pin_bitol_schemas.py` (by commit, with its SHA-256), with a negative control; `tests/integration/test_catalog_routes.py` validates each served contract (#26) |
| Every product's ODPS document is a valid ODPS v1.1.0 document built from its definition; each input port names the ODCS contract of one declared dependency, the output port the product's own, and every `contractId` resolves on the catalog to the contract that carries it | `tests/unit/test_products_odps.py`, offline, against Bitol's schema pinned in `tests/unit/bitol_schemas/`, with a negative control; `tests/integration/test_catalog_routes.py` follows every port (#26) |
| Every OpenLineage event is a valid `RunEvent`, and every facet is valid against its definition and sits where its kind belongs; a recalculation names its inputs at the exact versions used, its rule and its trigger | `tests/unit/test_openlineage.py`, offline, against the spec's schemas pinned in `tests/unit/openlineage_schemas/` by `scripts/pin_openlineage_schemas.py` (with each URL's SHA-256) and the platform's own (#124) |
| Every control-plane message is a valid CloudEvent whose id is derived from the version it announces and names the same trigger as PROV-O, and whose `dataschema` resolves to the schema that validates its data; a reader gets back exactly the event sent, discards what it does not know, and rejects anything else | `tests/unit/test_cloudevents.py`, offline, against the specification's JSON Schema pinned in `tests/unit/cloudevents_schemas/` by `scripts/pin_cloudevents_schema.py`; `tests/integration/test_write_path.py` reads the records from Kafka (#24) |
| Every published schema is exactly its model's export, a valid JSON Schema 2020-12 document identified by its own URL, and unchanged once published; each new version is numbered for what its change breaks | `scripts/export_schemas.py --check`, the `schemas` CI job, against the branch it merges into; `tests/unit/test_json_schema.py` and `tests/unit/test_schema_versions.py`, one case per row of `SPEC.md`'s table and reader (#25) |
| `domain/` knows no standard | `tests/unit/test_architecture.py`: `domain/` imports only pydantic and the standard library, and `adapters/standards/` only `domain` |

`validate_standards.py` runs in CI, in the `e2e (compose stack)` job after the end-to-end tests,
which leave the data every endpoint it reads needs (#109). It also runs by hand and in the demo.

## What comes next

[ADR 0007](adr/0007-metadata-standards-restated.md) decided the mappings, and every one is now built.
The alternatives rejected are in it and in [ADR 0004](adr/0004-metadata-standards.md), which it
supersedes. What remains is in the issues: products that depend on products (#38), versioned
definitions (#31), and a contract's quality rules once a quality score is measured (#35).
