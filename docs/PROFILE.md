# The descriptor profile: completeness, validity and usage restrictions

**Question:** what must a published version state about its completeness, its validity and its usage
restrictions, and how is that checked? **Reader:** a consumer of the catalog, a reviewer, and the
committee evaluating contribution 2 (§1.3).

The qualification's second contribution is a set of descriptors for completeness, validity and usage
restrictions, following Silva et al. (2024) (§1.3, §2.5). They are a **DCAT 3 profile**. DCAT 3 §4
defines one as "a specification for a data catalog that adds additional constraints to DCAT", so
every version that conforms to this profile also conforms to DCAT.

The three descriptors are general: nothing in them is about the public sector. Silva et al. proposed
theirs for government data, and the platform is validated on a public institution's case (D-051, D-052). Two of the
values a version states are specific. Its access rights and frequency come from the EU's authority
tables, and its law is the Brazilian LGPD. Both are mapped in `adapters/standards/`.

- **It mints nothing.** The profile adds no property and no class.
- **Its documentation.** It is documented by the five components of DCMI's Singapore Framework
  (2008).
- **What it does not claim.** It is not a Singapore Framework application profile. That needs a
  Description Set Profile written in DC-DSP, which this profile does not have
  ([ADR 0007](adr/0007-metadata-standards-restated.md), decision 6; D-037).

| | |
|---|---|
| Version | 1.0.0 |
| Constraints | [`profile.csv`](schemas/profile/1-0-0/profile.csv), a DCMI Tabular Application Profile (DCTAP), and [`prefixes.csv`](schemas/profile/1-0-0/prefixes.csv) |
| Identifier | `https://w3id.org/event-driven-data-product-architecture/schemas/profile/1-0-0/profile.csv`, served from GitHub Pages ([ADR 0006](adr/0006-project-identifier.md)) |
| Applies to | Each version of Base Data or of a Data Product, as the catalog serves it at `…/versions/{v}/dcat` |

## 1. Functional requirements

From a version's own description, and without the platform's vocabulary, a consumer can tell:

1. **Completeness**: whether the information the version's definition requires is all present. This
   is the paper's *Completude*.
2. **Validity**: until when the version is current, given how often its source is updated. This is
   the paper's *Validade*, "a diferença entre a periodicidade e a data de modificação do recurso".
3. **Usage restrictions**: who may access the version, under which policy and which licence. These
   are the paper's *Direitos*, *Licença* and *Limitações*, stated as terms a consumer can act on,
   not as free text.

Each descriptor is computed from the version's persisted records, so two readings of one version
agree.

## 2. Domain model

The domain model is DCAT 3's, with DQV for quality and ODRL for policies. The profile defines no
class.

| Entity | Class | Vocabulary |
|---|---|---|
| A version | `dcat:Dataset` with a `dcat:version` | DCAT 3, W3C Recommendation |
| A quality measurement | `dqv:QualityMeasurement` | DQV, W3C Note |
| A usage policy | `odrl:Set` | ODRL 2.2, W3C Recommendation |

The platform mints one individual for the profile: the completeness metric, `edp:completenessMetric`,
a `dqv:Metric` in the dimension `ldqd:completeness` ([`vocab.ttl`](vocab.ttl)). DQV leaves metrics
to whoever publishes them.

## 3. Constraints

| Shape | Property | Vocabulary | Cardinality | Value |
|---|---|---|---|---|
| `version` | `dqv:hasQualityMeasurement` | DQV | 1 or more | a `measurement`; exactly one is of `edp:completenessMetric`, from 0 to 1 |
| `version` | `dct:valid` | DCMI Metadata Terms | exactly 1 | an ISO 8601 interval, `start/end` or `start/` |
| `version` | `dct:accessRights` | DCMI Metadata Terms | exactly 1 | a concept of the EU access-right table |
| `version` | `odrl:hasPolicy` | ODRL | exactly 1 | a `policy` |
| `version` | `dct:license` | DCMI Metadata Terms | 0 or 1 | an IRI |
| `policy` | `dct:identifier` | DCMI Metadata Terms | exactly 1 | the policy's declared name |
| `policy` | `odrl:permission` | ODRL | 1 or more | a blank node |
| `measurement` | `dqv:isMeasurementOf`, `dqv:value` | DQV | exactly 1 each | a metric's IRI; an `xsd:double` |

DCTAP leaves some of its reading to each profile ([primer](https://www.dublincore.org/specifications/dctap/primer/)).
This profile is read as follows:

- **Which nodes a shape applies to.** `version` applies to each node with a `dcat:version`. `policy`
  and `measurement` apply to the values that name them in `valueShape`.
- **Cardinality.** `mandatory` `TRUE` means at least one value. `repeatable` `FALSE` means at most
  one.
- **`valueShape`.** Every value conforms to the named shape, whether the property is repeatable or
  not.
- **Constraint values.** Picklist items are separated by `|`. A `pattern` is one regular expression,
  matched against the whole lexical form.
- **Literals and prefixes.** A literal with no datatype is an `xsd:string`, as in RDF 1.1. Prefixes
  are declared in `prefixes.csv`, the two-column table the primer proposes.
- **Notes.** What the table cannot express is in its notes, and the test checks those notes by name.

## 4. Usage guidelines

How each value is computed is in [`METADATA_STANDARDS.md`](METADATA_STANDARDS.md), on the row of the
field it comes from. A consumer reads each descriptor as follows.

- **Completeness** is 1 by construction today: the orchestrator skips a product with a missing
  input, and a connector rejects empty input.
  - A consumer can check a product's value against its PROV plan, whose input ports are the
    definition's dependencies.
  - The value becomes informative when a source delivers many rows (M3, #35).
- **Validity** says when the version is current. It is not `dct:temporal`, which is the period the
  data describes.
  - A missing end means the version is current until it is replaced: the frequency has no period
    (`AS_NEEDED`, `CONT`, `IRREG`).
  - An end equal to the start means the version was never current: a product was computed from an
    input that was already out of date.
  - The end is an expectation drawn from the declared periodicity. A source that publishes late makes
    it optimistic.
- **Usage restrictions** are three properties:
  - `dct:accessRights` is a concept of the EU table.
  - The ODRL policy grants `odrl:read`, and `dct:identifier` names it.
  - `dct:license` appears only when the governance metadata declares a licence. None is declared
    today, and none is invented.

## 5. Encoding

The encoding is JSON-LD 1.1, as the catalog serves each version at
`/base-data/{id}/periods/{period}/versions/{v}/dcat` and at
`/data-products/{id}/periods/{period}/versions/{v}/dcat`. Every statement is in the default graph,
and the compact IRIs use the catalog context's prefixes.

## Versions

The profile's version follows Semantic Versioning, from a publisher's side:

- **MAJOR**: a version that conformed may no longer conform, because a constraint was added or
  tightened.
- **MINOR**: a constraint was relaxed, or an optional property was added.
- **PATCH**: only notes or labels changed.

A published version never changes. The `schemas` job fails when a file under
`docs/schemas/profile/` that is on `main` changes (`scripts/export_schemas.py`).

## How it is checked

[`tests/unit/test_profile.py`](../tests/unit/test_profile.py) reads the table as section 3 says, and
fails in any of these cases:

- the table breaks DCTAP: its twelve elements, the primer's value sets, or an undeclared prefix;
- a profiled property is not a DCMI Metadata Terms, DQV or ODRL term defined in its pinned
  vocabulary, or it is in the fifteen-element namespace;
- the `version` shape constrains anything beyond ADR 0007's five properties;
- a version the catalog publishes, of Base Data or of a product, breaks a constraint.

Seven broken versions show that the check rejects what it should.
