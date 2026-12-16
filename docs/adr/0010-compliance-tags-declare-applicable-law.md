# ADR 0010: A compliance tag declares which law applies, never that it is met

- Date: 2026-12-13
- Status: accepted. The agent's recommendation under the maintainer's decision R9 (2026-12-12) and
  steer (2026-12-13), which settles decision 1. Approved by the maintainer on 2026-12-15, except
  decision 4: for products it is superseded by
  [ADR 0011](0011-laws-propagate-with-recorded-breaks.md) (2026-12-16), under which a product inherits
  its inputs' laws unless it declares a break with a reason. The second bad consequence below, a
  product's laws not checked against its inputs', goes with it.
- Implementation: #177, in two PRs: records name their schema, then the member.

## Context and problem statement

§4.4.4 (p. 23) rejects metadata with "missing compliance tags". Listing 4.2 (p. 22) has
`governance.compliance_tags`, with the example value `LGPD_compliant`. The code has an optional
list of free strings, empty by default. Two writers set it, the TXT connector and the GDP
definition, both to the listing's `LGPD_compliant`. Nothing requires the list, and nothing acts on it
(D-040; F-003, instance 2).

The maintainer decided R9 on #177:

- a tag is a term of a published, versioned concept scheme, and an unknown term is rejected;
- the scheme reuses an authority's terms and coins only where none exists;
- the member is required, and an explicit term declares that no obligation applies, so that
  "nobody considered it" and "none applies" stop reading the same.

R9 leaves two questions, in this order (maintainer, 2026-12-13): what a tag asserts, and then
whose terms it uses. The two candidate meanings are not variants of one idea:

- **Applicability.** A tag states that an asset is subject to an obligation, for instance that
  it carries personal data under a regime. That is a classification the platform can act on.
- **Attestation.** A tag states that an asset satisfies a regulation, as `LGPD_compliant` reads
  today. The platform has no basis for that claim and no way to verify it.

## Decision drivers

- **Claim only what the platform enforces.** A claim written apart from any enforcement is F-003's
  first shape. Adopting one inside the governance surface would add an instance to the finding this
  platform documents.
- **Reuse an authority's term, coin only for a gap** (ADR 0007, decision 6; D-036).
- **One source.** The terms the model accepts, the published scheme and the projection come from
  one source (F-003; #189).
- **Standards at the boundary.** `domain/` holds a closed set of codes. `adapters/standards/` maps
  each code to an IRI, as `update_frequency` maps to the EU Frequency table (D-036).
- **Checked offline.** Every term published is checked against its vocabulary, pinned (#123), and
  every check is shown to fail (`TESTING.md`).

## Considered options

### What a tag asserts

1. **Applicability: the laws whose obligations apply to the asset** (chosen, decision 1).
2. **Attestation: the asset complies with a law.** Rejected. The platform cannot check it, so it
   would be a claim written apart from any enforcement.
3. **Both, under one member.** Rejected. Nothing in the platform needs an attestation, and a
   member holding both would leave `lgpd` ambiguous between "applies" and "is met".

### Whose terms: the W3C Data Privacy Vocabulary, evaluated first

DPV 2.3 is the Data Privacy Vocabularies and Controls Community Group's Final Community Group
Report of 2026-02-25. It is published at W3C, but it "is not a W3C Standard nor is it on the W3C
Standards Track". It is serialized as RDFS and SKOS, and its properties declare
`dcam:rangeIncludes`, not `rdfs:range`. What it offers for this decision:

| Need | DPV 2.3 | Used |
|---|---|---|
| "this law applies to this asset" | `dpv:hasApplicableLaw`, "Indicates applicability of a Law" | Yes |
| A law | `dpv:Law`, "A law is a set of rules created by government or authorities" | Yes, to type the LGPD |
| Brazil as a jurisdiction | `loc:BR`, with `dpv:hasJurisdiction` | Yes, in the LGPD's description |
| "no law applies" | `dpv:NotApplicable`, "the information or context is not applicable". DPV's own idiom puts it as the object of a relation (`dpv:hasPersonalData dpv:NotApplicable` for "personal data is not involved") | Yes |
| The LGPD (Lei nº 13.709/2018) | **None.** The LEGAL extension models laws and authorities for the EU and for other jurisdictions; Brazil is not among them. It has no LGPD and no ANPD | **The gap** (decision 3) |
| Personal-data categories | `dpv:PersonalData`, `dpv:NonPersonalData`, `dpv:AnonymisedData`, `dpv:SensitivePersonalData`. The `pd:` special categories follow GDPR art. 9, not LGPD art. 5 II | No: a tag declares the law, not the data's category |
| Legal bases | `dpv:LegalBasis` and its kinds, drawn from the GDPR | No: the platform records no processing |
| Attestation | `dpv:hasComplianceStatus` (`dpv:Compliant`, `dpv:ComplianceUnknown`…), `dpv:hasLawfulness` | No (decision 1). Decision 2 says what an attestation would need |

The options:

1. **DPV's relation and its "not applicable", with the law named by its authority's identifier**
   (chosen, decisions 2 and 3).
2. **DCAT-AP 3's `dcatap:applicableLegislation`.** The catalog otherwise follows DCAT-AP's
   governance choices, so this is the nearest candidate. Rejected on its meaning: "the
   legislation that mandates the creation or management of" the dataset, which is what a
   High-Value Datasets regulation does. A law whose obligations bind a dataset is a different
   relation. It also has no term for "none applies".
3. **An ODRL duty**, since the catalog already publishes access as ODRL. Rejected. A duty is an
   action a policy requires of a party. Stating LGPD's obligations as duties would mean modelling
   the law's content, which is attestation's burden in another form.
4. **Everything under `edp:`.** Rejected: DPV has the relation and the "none" term.

### How the LGPD is named

1. **Its LexML URN, `urn:lex:br:federal:lei:2018-08-14;13709`** (chosen, decision 3).
   - LexML Brasil, the Brazilian public network for legislative and legal information, issues
     the URN.
   - `https://www.lexml.gov.br/urn/` resolves it to "Lei nº 13.709, de 14 de Agosto de 2018 - Lei
     Geral de Proteção de Dados Pessoais" (checked 2026-12-13).
   - The law's identifier is then the authority's own. What the platform adds is a description: a
     `dpv:Law` with jurisdiction `loc:BR`.
2. **`edp:LGPD`.** Rejected: it would coin an identifier that a Brazilian authority already issues.
3. **The URL of the law's text on the Planalto site.** Rejected: that is a document's location, not
   the identifier LexML was designed to provide.

### The member's name

1. **`applicable_laws`, after `dpv:hasApplicableLaw`** (chosen, decision 2). The name is part of
   the claim. Every stored record, payload and SQL reader sees the member's name before any
   projection.
2. **`compliance_tags`, as in Listing 4.2.** Rejected. `compliance_tags: ["lgpd"]` still reads as
   "LGPD compliant", the attestation decision 1 rejects. The divergence row keeps the trace to
   Listing 4.2.

### Which records carry it, and where a product's comes from

1. **Every Base Data and product version declares it: Base Data through its producer's connector, a
   product through its definition** (chosen, decision 4).
2. **A product's laws derived as the union of its inputs'.** Rejected: aggregation can take data out
   of a law's scope, since anonymized data is not personal data (LGPD art. 12). The case study is
   that case. §2.7's SE requirement (p. 10) cites the LGPD, and the system "must allow the sharing
   of consolidated indicators without exposing the sensitive raw data that fueled them". Union would
   place GDP under LGPD because services revenue is.
3. **A product may not declare fewer laws than its inputs, unless its rule declares the discharge.**
   Rejected for now. The rule registry would have to record which rules anonymize, and who decided
   so and when. Nothing records that yet.

## Decision

1. **A tag declares that a law applies to an asset. It never attests that the law is met.**
   `LGPD_compliant` is retired. The platform records which laws bind a version, a classification it
   validates and publishes. It does not record a verdict it cannot check.
2. **The member is `governance.applicable_laws`.** It is a required, non-empty set of codes from a
   closed set:
   - `lgpd` is published as `dpv:hasApplicableLaw <urn:lex:br:federal:lei:2018-08-14;13709>`;
   - `not_applicable` is published as `dpv:hasApplicableLaw dpv:NotApplicable`, the explicit
     declaration that no law in the set applies.

   `not_applicable` excludes every other code. An unknown code, an empty set or a missing member is
   rejected at every write. An attestation, if one is ever needed, is not a tag. It is a separate
   record naming:
   - the law;
   - the verdict, in DPV's compliance statuses;
   - who attested (`prov:wasAttributedTo`);
   - when (`prov:generatedAtTime`).

   Nothing builds one now.
3. **The platform coins one term, the scheme.** `edp:applicableLaws` is a `skos:ConceptScheme`
   whose top concepts are exactly the IRIs of decision 2. The LGPD's URN is described in it as a
   `dpv:Law` and a `skos:Concept`, with `dpv:hasJurisdiction loc:BR`, its Portuguese title, and its
   LexML page. `edp:complianceTag` leaves the vocabulary. No document carrying it was ever published
   outside development, since the namespace is not yet registered (R7), and `edp:onDemand` left the
   same way (D-036).
4. **Each version declares its own laws.**
   - **Base Data:** the producer declares them through its connector. Services revenue declares
     `lgpd`, following §2.7's scenario, and industrial production `not_applicable`.
   - **A product:** its definition declares them, and the product version carries them. GDP
     declares `not_applicable`, the consolidated indicator of the same scenario.
   - **Not checked:** the platform does not check a product's laws against its inputs' (the
     options above).
5. **One source.**
   - **The domain's closed set** (a `Literal` in `domain/metadata.py`) is what the model validates
     and what the published JSON Schema enumerates.
   - **The projection's map** from code to IRI (`adapters/standards/namespaces.py`) covers that set
     exactly.
   - **`docs/vocab.ttl`'s scheme** is generated from the same map.
   - **The exclusion of `not_applicable`** is published in the JSON Schema (`if` the set `contains`
     it, `then` `maxItems: 1`), so it reaches #178 expressed, not lost.
   - **The scheme's version** is the version of the record schemas that enumerate its codes. Adding
     or removing a code is classified by `SPEC.md`'s table, like any enum change.
6. **A MAJOR version, and records that name their schema.**
   - `IngestionPayload`, `BaseDataMetadata` and `DataProductMetadata` go to 2.0.0.
   - This is the first major change to a stored record, so records name their schema from now on
     (ADR 0005, decision 5).
   - The catalog keeps no reader for major 1, and refuses a record of a major it does not read.
     No major-1 record exists outside a development volume, and `docker compose down -v` resets
     one, as D-021 did.
   - A major-1 record could not be upcast honestly anyway. An empty list or `LGPD_compliant` says
     nothing about which law applies, and reading either as `not_applicable` would forge the very
     declaration R9 requires.

## Consequences

- **Good.** Every version declares which laws bind it, and "none" is a declaration with a name.
  §4.4.4's rejection of missing tags holds at every write.
- **Good.** The terms are DPV's and LexML's. The platform coins one scheme, not a vocabulary of laws.
- **Good.** The platform can act on applicability. Access by law, retention and refusal become rules
  over a validated member. None of them is built here.
- **Bad.** Applicability is declared, not verified. The platform cannot tell from a value whether
  it is personal data, so a producer that declares `not_applicable` wrongly is believed. The same
  holds for every producer declaration, `update_frequency` included.
- **Bad.** A product's laws are not checked against its inputs'. A definition can declare
  `not_applicable` over an LGPD input, which the case study does by design, with no record of why.
  Option 3 above would close this, and it needs the registry to say which rules anonymize.
- **Bad.** DPV is a Community Group report, not a W3C Recommendation, and the weakest authority in
  the standards table beside DQV. The URN of the LGPD is outside DPV entirely.
- **Bad.** Development volumes from before the change must be reset.
- **Neutral.** That LGPD applies to the services-revenue input is the qualification's premise for
  its scenario (§2.7, SE). The platform did not establish it. An aggregate is not personal data,
  but raw data that identify sole proprietors would be.

## Confirmation

- **The model** (`tests/unit/test_metadata.py`) rejects each of these:
  - an unknown code;
  - an empty set;
  - a missing member;
  - `not_applicable` together with a law.
- **The published schema** rejects the same four documents, run through a JSON Schema validator
  (`tests/unit/test_json_schema.py`). Its enum is the domain's set.
- **The projection** (`tests/unit/test_projections.py`):
  - the map covers the set exactly;
  - DCAT publishes `dpv:hasApplicableLaw` with the mapped IRI.
- **The term check** (#123) covers `dpv:`, against DPV 2.3 pinned with its SHA-256. A negative
  control shows that a term DPV does not define fails it.
- **The vocabulary** (`tests/unit/test_vocabulary.py`): the scheme's top concepts in `vocab.ttl` are
  exactly the map's IRIs.
- **The catalog** refuses a stored record of a major it does not read
  (`tests/integration/test_catalog_routes.py`).
