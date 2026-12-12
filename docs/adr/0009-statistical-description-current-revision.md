# ADR 0009: The statistical description shows each period once, at its current revision

- Date: 2026-12-12
- Status: accepted. The agent's recommendation, making [ADR 0007](0007-metadata-standards-restated.md)'s
  decision 5 concrete where it leaves the choice to #27. Approved by the maintainer on 2026-12-12,
  with one requirement: the cube is a snapshot that identifies itself, so that a citation of it
  cannot silently change meaning when a revision lands. Every observation must name the exact
  product version it derives from, linking the statistical view back into the lineage chain.
  Decision 1 already does this; the first amendment adds the test that proves it.
- Implementation: #27.

## Context and problem statement

ADR 0007 (decision 5) publishes each product as a W3C RDF Data Cube data set with the SDMX
content-oriented concepts. It publishes no SDMX messages and does not adopt DDI. It leaves to #27
how revisions appear.

The Data Cube Recommendation (W3C, 2014) does not settle that:

- It defines a data set as observations and forbids two observations in one data set with the same
  value for every dimension (IC-12).
- It says nothing about revised values. It leaves derivation between data sets out of scope (§8.4).

The platform's products are revised. A period is recomputed when an input is corrected (ADR 0003;
§5.3's scenario, D-023). Each revision is immutable and individually citable at DCAT's revision
level (D-022).

Three smaller choices follow from the Recommendation's own checks:

- the terms that carry the period and the value;
- the form of a period's value, since IC-4 requires every dimension to declare a range;
- the unit of measure, which SDMX attaches to most indicators and the metadata model does not
  record.

## Decision drivers

- **One fact, one place.** DCAT already publishes each product's series, periods and revisions
  (D-022). The cube must not become a second catalog of them.
- **Mint nothing.** A term an authority defines is reused as it is (ADR 0007, decision 6).
- **Checked by the standard's own constraints.** The Recommendation gives its integrity
  constraints as SPARQL ASK queries, so well-formedness can be a test rather than a claim (F-002).
- **A naive reader gets the right series.** Charting or summing the observations must not count a
  revised period twice.

## Considered options

### How revisions appear

1. **One observation per period, at its current revision** (chosen, decision 1).
2. **A vintage dimension.** Every revision is an observation, keyed by period and version.
   Rejected for two reasons:
   - No vocabulary defines that dimension, so it would be minted under `edp:`.
   - A reader that ignores the dimension counts every revised period twice.
3. **One data set per revision.** Rejected: the series becomes one-observation data sets that a
   reader must reassemble, which repeats DCAT's revision level in another vocabulary.

### A period's value

1. **An `xsd:gYearMonth` literal** (chosen, decision 2). The key is ISO 8601 `YYYY-MM`
   (`domain/metadata.py`), already a valid `gYearMonth`. The literal is self-contained, and IC-0's
   datatype consistency checks it.
2. **An interval IRI from `reference.data.gov.uk`**, as the Recommendation's examples use.
   Rejected: an external service the project cannot vouch for would hold the meaning of every
   observation's key.

### The terms

1. **The SDMX-RDF terms themselves** (chosen, decision 2). `sdmx-dimension:refPeriod` declares
   `rdfs:range rdfs:Resource`, which satisfies IC-4, and `sdmx-measure:obsValue` is the default
   measure.
2. **Subproperties of them**, which the Recommendation's example prefers for readability. Rejected:
   each would mint a term with no reader.

### The unit of measure

1. **None until the product definition declares one** (chosen, decision 4).
2. **A unit field in each version's business metadata.** Rejected: the unit belongs to the product,
   not to each version, so it would be published once per revision. The definition, where it
   belongs, has no model until #176.
3. **A unit written in code for each product.** Rejected: a value that no producer declared.

## Decision

1. **One `qb:DataSet` per product, and one `qb:Observation` per reference period.**
   - The observation carries the value of the period's current revision: the one DCAT marks
     `dcat:hasCurrentVersion`. It links to that revision with `prov:wasDerivedFrom`.
   - Earlier revisions are not observations. They stay citable at DCAT's revision level (D-022), so
     the cube reads as the series stands now, and its history is one link away.
2. **The structure reuses the SDMX-RDF terms and mints none.** The data structure definition has
   one dimension, `sdmx-dimension:refPeriod`, and one measure, `sdmx-measure:obsValue`, each used
   directly. A period is an `xsd:gYearMonth` literal, and a value an `xsd:double`.
3. **The cube is a distribution of the product's DCAT series, not a second catalog entry.** The
   series lists it under `dcat:distribution`, with `dct:conformsTo` the Recommendation. The data
   set itself carries the Dublin Core terms the Recommendation's §9 asks for (`dct:title`,
   `dct:publisher`), and nothing that DCAT already states.
4. **No unit of measure until the product definition declares one.** Once #176 gives definitions a
   model, a unit declared there is published as `sdmx-attribute:unitMeasure`, attached to the data
   set. Until then the cube is silent about its unit. The Recommendation allows that, since
   attributes are optional.
5. **Nothing newly exposed.** Every value in the cube is already served by the catalog, in each
   product version's native and DCAT payloads. The cube adds a vocabulary, not access.

## Consequences

- **Good.** A statistical reader gets the current series in SDMX's own terms, with no registry and
  no message format (D-028).
- **Good.** No revision is lost. Each observation names the revision it shows, and DCAT keeps the
  rest.
- **Bad.** The cube alone cannot answer "what was published for January before the correction". DCAT's
  revision level answers it.
- **Bad.** Until #176 and the change after it, no unit is published. An indicator without its unit
  is incomplete as statistics.
- **Bad.** A `gYearMonth` literal joins less readily with other publishers' cubes, which often key
  periods by interval IRIs.

## Confirmation

- #27's tests run the Recommendation's integrity constraints that are SPARQL ASK queries (IC-1 to
  IC-19) over the projection of a product with a revised period, together with the SDMX-RDF
  vocabulary. They fail on any violation. IC-12 fails if a revision becomes a second observation.
  IC-20 and IC-21 are templates for hierarchical code lists, which the cube does not use, and IC-0
  is datatype consistency, which parsing the typed literals checks.
- A test asserts that each observation's value and `prov:wasDerivedFrom` are its period's current
  revision.
- #123's term check covers `qb:` and the SDMX-RDF namespaces: every term the cube publishes is
  defined in its vocabulary.

## Amendments

- 2026-12-12 (#191): Adds a confirmation, the requirement of the maintainer's approval. #27's tests
  dereference each observation's `prov:wasDerivedFrom` on the catalog and find there the revision
  whose value the observation carries. A downloaded cube then names the version behind every value,
  and a later revision cannot change what a citation of it meant without the cube saying so.
  Latest-wins at the publication layer has the shape of F-001's first instance (D-010), where a
  product read whatever input was latest. It holds here only because each observation pins its
  source.
