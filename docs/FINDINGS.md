# Findings

**Question:** what did building the platform show that was not known, or chosen, beforehand?
**Reader:** the author writing the dissertation's results and discussion, and the committee asking
what the work found rather than what it built.

A finding is an empirical result of having built the thing. It is what distinguishes a
dissertation from a technical report. Three records, three questions
([ADR 0008](adr/0008-the-record-changes-only-forward.md), decision 6):

- an [ADR](adr/) records a **choice** among options;
- a [divergence row](DIVERGENCE_LOG.md) records where the implementation **departs** from the
  qualification;
- a finding records what building it **showed**.

Whether the dissertation may assert one, and what would refute it, is a row of
[`evaluation/CLAIMS.md`](evaluation/CLAIMS.md).

A finding has one entry, however many instances support it. One that changes what the
qualification claims also gets a divergence row that cites it. [`THESIS_MAP.md`](THESIS_MAP.md)
places each finding in the dissertation.

## Template

```markdown
## F-NNN: <the claim, as one sentence that could be false>

- Status: established | open | refuted, with the date.
- Research questions: RQn (§3.1). Divergence row: D-0NN, or none.

### Claim
What holds, stated so that an instance could contradict it.

### Instances
One subsection each:
- what was built;
- what went wrong, or would have;
- how it was found;
- the evidence (PR, test, row);
- its state: fixed, guarded, or open.

### Mechanism
Why the instances share a cause, so the claim reaches past them.

### What fails if it recurs
The checks that now stand where each instance was, and what has none.

### Limits
What it does not show; threats to validity. A claim that reaches past the instances, such as
"a limit of the approach", names the open issues that were checked for a change that would refute it.

### In the dissertation
Where it lands, by section.
```

## F-001: An append-only data model does not by itself produce an auditable one

- Status: established, 2026-12-11. Named by the maintainer from instances 1 to 3; instance 4 was
  found while writing this entry, and instance 5 by the cold-start test of the record (#173,
  2026-12-12).
- Research questions: RQ4 (TR), and RQ3 (GV) for instance 2. Divergence row: D-038.

### Claim

Every Base Data and Data Product record here is immutable and versioned: rows are inserted and
never updated (D-003). Yet five times a record could silently come to mean something other than
what it meant when it was written. Each time the cause was the same: the record depended on
mutable state outside its version chain. Append-only storage makes rows immutable; it does not
make what a row means immutable. A record is auditable only if everything its meaning depends on
meets one of two conditions:

- it is inside the version chain, versioned and referenced by key;
- or it is itself immutable.

### Instances

#### 1. The latest input, whatever its period (D-010; fixed)

- **What was built.** The baseline recalculated a product from the latest version of each
  dependency, whatever its `reference_period`, and products had no reference period. "Latest" is
  a query over current state, so which inputs a product combined depended on when the run
  happened.
- **What went wrong.**
  - In the demo, GDP v2 combined industrial production for 2026-02 with services revenue for
    2026-01.
  - A correction of an old period counted as the newest reading.
  - "What was January's GDP, and which inputs produced it?" therefore had no answer.
- **How it was found.** The M0 baseline audit (#3).
- **The fix.**
  - The period joined every key ([ADR 0003](adr/0003-reference-periods.md); D-018, D-021,
    D-022).
  - A recalculation for period P reads each dependency's latest version *for P*, and a validator
    rejects a product whose inputs refer to another period.
- **Evidence.** `tests/e2e/test_gdp_propagation.py` (D-023). A revised January input yields
  January's next revision, whose lineage differs from the previous one in exactly the revised
  entry. The superseded revision is still served unchanged.

#### 2. Read paths that bypassed the model (D-035; fixed)

- **What was built.** Every write was validated by the closed models. The catalog's native
  payloads and history rows, however, served the stored JSON without reading it through any
  model, and the SQL consumption views read it by JSON path.
- **What went wrong.** What a stored record meant at read time was decided by mutable serving
  code and view definitions, not by the model that validated it. A member renamed in the model
  would read as `NULL` in a view that filters on it: an immutable, validated record published
  unvalidated.
- **How it was found.** A test that wrote a record as a newer writer would (#151), not by review.
- **The fix.**
  - #151 read the catalog's payloads through the open reader.
  - #156 (#160) made that a check: Python reads stored metadata only through the open reader, and
    every path a view reads must be a member of the model stored in that table.
- **Evidence.** `tests/unit/test_read_paths.py`.

#### 3. The product definition (ADR 0007, decision 6; guarded, open until #31)

- **What was built.** Two things read `data_product_definition`, one unversioned row per product:
  - a product version's completeness (#164);
  - the PROV plan's input ports.
- **What would go wrong.** If a definition changed, every past version would report a
  completeness computed against today's definition, not the one it was computed under.
- **How it was found.** Scoping #134 (2026-12-10), before completeness shipped. The ADR records it
  as a precondition.
- **The guard.** The precondition holds only because a definition is inserted once and never
  updated. `tests/unit/test_definitions.py` (#164) fails on any code that would update one.
- **Open.** #31 loads definitions from YAML, which makes them changeable. Before it lands,
  definitions must be versioned, and each product version must record the definition it was
  computed under.

#### 4. The raw-data pointer (D-007; open, #36)

- **What was built.** `provenance.raw_data_pointer` is a `file://` path to the source file inside
  the image, or a mock URL (`adapters/sources/`).
- **What would go wrong.** A Base Data version's provenance resolves to whatever the file holds now.
  Rebuilding the image with a new `data/*.csv` changes what every past version's pointer leads to,
  and nothing records that it did.
- **How it was found.** D-007 recorded the missing raw zone as a gap of scope in M0. It was
  recognized as an instance of this finding while this entry was written.
- **Open.** #36 stores an immutable copy of each payload as received (§4.5.1) and points the
  version at it.

#### 5. The product definition, read through no model it was written with (D-039; open, #176)

- **What was built.** A product definition's business and governance blocks are copied into every
  version computed from it, and the catalog serves its dependencies. `api/seed.py` writes the
  definition through a persistence class, not a closed domain model. The orchestrator reads its
  blocks with closed models, and the catalog reads its dependencies through no model at all.
- **What would go wrong.** What a definition means is decided by whichever code reads it today,
  not by a model it was validated against when written: the mechanism of instance 2, on the input
  the control plane executes.
- **How it was found.** By reading, not by a check: the cold-start test (#173, G-01). The check
  written for instance 2 scans only the `asset_metadata` column, so it could not see these reads.
- **Open.** #176 gives definitions a model and a published schema, writes them closed, reads them
  open, and extends `tests/unit/test_read_paths.py` to their columns, before #31.

### Mechanism

What fails is not immutability; every row stayed as written. Each record took part of its meaning
from something it did not pin. Each kind of dependency differs:

| Instance | Kind of dependency |
|---|---|
| 1 | a query over current state ("latest") |
| 2 | an interpreter not bound to the record's model (view and serving code) |
| 3 | configuration (a definition row) |
| 4 | storage (a file path) |
| 5 | an interpreter not bound to any model (the definition's readers) |

What they share is the outcome. Nothing errors when the dependency changes: the record simply
starts to mean something else. That is why the condition has to be designed in and checked rather
than noticed. The same mechanism acted on the project's own record: accepted ADRs lived in
mutable files, and two were edited in place after acceptance (ADR 0008, decision 4).

**A guarded sibling: business-rule formulas.**

- A product records `(rule_id, rule_version)`, and the formula lives in code (D-019).
- The registry refuses a second registration of a version, and a test pins Eq. 4.1 for GDP
  `v2.1`.
- Editing a registered version's body in source would still de-anchor every product computed
  under it. Only that version's own test would notice, and only because one exists.

### What fails if it recurs

| Instance | Check |
|---|---|
| 1 | the period validators (`tests/unit/test_metadata.py`) and the end-to-end scenario (`tests/e2e/test_gdp_propagation.py`) |
| 2 | `tests/unit/test_read_paths.py` |
| 3 | `tests/unit/test_definitions.py`, until #31 versions definitions |
| 4 | nothing yet: #36 |
| 5 | nothing yet: #176 extends `tests/unit/test_read_paths.py` to definitions |
| Rule formulas | the registry, and one test per registered version, by convention (`CLAUDE.md`) |

No check asks the general question: what does this record's meaning depend on that its version
chain does not pin? It is asked in review, and this entry is the reason to ask it.

### Limits

- **One platform, one case study, one development process.** The instances are independent in
  cause and in how they were found (an audit, a test, design scoping, a gap of scope). They are
  not a sample of anything. Instance 5 adds a fifth way: a cold reading of the record.
- **A necessary condition, not a sufficient one.** Pinning every dependency is shown to be
  needed, not shown to be enough.
- **Not shown to be new.** The qualification already cites the provenance literature for
  auditability and reproducibility (§2.4; Simmhan et al., 2005). How this result relates to it is
  for the dissertation to argue; this entry does not.

### In the dissertation

- **§4.7 (persistence and re-runability):** the condition beside the hybrid versioning proposal.
- **§4.4.2:** what lineage must pin besides input versions: the rule version, the definition and
  the raw bytes.
- **§4.4.4:** validation binds read paths (instance 2).
- **The results and discussion:** a contribution in its own right.
- **§5.3's evaluation** reports instance 1's test; the architectural review (#152) reports
  instances 2 to 5 against TR, DQ and GV.

## F-002: In every area where a claim stated only in prose was first checked, at least one was false

- Status: established, 2026-12-11. The agent's proposal, from the record of M1 and M2; the
  maintainer may reject it. Renamed on 2026-12-16: the title said that a claim "held only once a check
  enforced it", which the limits below do not support (CL-009 in
  [`evaluation/CLAIMS.md`](evaluation/CLAIMS.md)).
- Research questions: all four, through the evaluation's validity. Divergence row: none. It
  changes no claim of the qualification; it bears on how the evaluation is argued.

### Claim

When a property of this artifact was stated in prose or by convention and then first checked
mechanically, it was found false at least once, in every area it was tried in. Review had read
each of these claims and accepted it.

### Instances

1. **Architecture.**
   - The claim: `ARCHITECTURE.md` said the orchestrator "consumes only".
   - What a check found: it also publishes `data_product.recalculated`. The fact check of #98
     found this, and the plane rules became tests (#110, #127; D-025).
2. **Governance.**
   - The claim: D-012 said the consumption views enforce access by sensitivity.
   - What a check found: `v_lineage_edges` showed a restricted input's value to `bi_reader`, and
     the timeline view showed a restricted product. #100 found this, fixed in #118 with tests
     (D-024).
3. **Standards.**
   - The claim: the projections' tests passed.
   - What a check found: mutation testing (#103) scored the unit suite at 15.4% on the layers
     without I/O. Raising it to 96.2% made checks find three defects:
     - a second IRI for the catalog's endpoint (#122);
     - `prov:describes`, a term PROV never defined, in every PROV document (#123, #131);
     - OpenLineage facets with a version that does not exist, a job facet on datasets, and
       custom facets with no published schema (#124, #132).

     The figures are in `TESTING.md`.
4. **The record.**
   - ADRs: accepted ADR bodies were immutable by convention, and two were edited after
     acceptance (ADR 0008).
   - Divergence rows: their rationale was required by convention, and eleven rows give fewer
     than twenty words of it.
   - Both are checked since #171.
5. **The record, read cold** (#173, 2026-12-12).
   - The claims:
     - `SPEC.md`: every write is closed, and every read between planes is open.
     - ADR 0005's confirmation: the ingestion route's tests reject an unknown payload member.
     - `cloudevents.parse`: it reads "in `docs/SPEC.md`'s order".
     - #149's commit: a reader in any language validates against exactly what the platform
       enforces.
   - What was found:
     - Product definitions are written through no closed model, and read closed across planes
       (D-039, #176).
     - The route's only test rejects an unknown value, not an unknown member.
     - The parser validates the envelope before it checks the version (#179).
     - The published schema accepts a product that the model rejects. This was confirmed by
       running a schema validator (D-041, #178).
   - How it was found: a fresh agent, given only the repository, drafted §4.4.4 from the record.
     Unlike instances 1 to 4, these claims were found false by reading, not by a check. Each now
     has an issue or a row that will give it one.

### Mechanism

Prose and convention are checked once, when they are reviewed. Code changes afterwards, and nothing
fails when the two drift apart. ADR 0002 (decision 9) draws the consequence: "a structural claim
that no check enforces is a description". From ADR 0004 on, every ADR names the check that fails
when it is broken (MADR's confirmation).

### What fails if it recurs

The confirmation section of each ADR from 0004 on, and the checks it names. A new claim without one
is a description until it gets one.

### Limits

- **Selection.** These are the claims that were checked and failed. Claims that held when first
  checked are not counted here, so this shows that unchecked claims failed, not how often.
- **A partly circular discovery.** Some instances were found by checks written because an earlier
  instance had been found.
- **Instance 5 is a reading, not a check.** It shows the same pattern of unenforced claims, but it
  rests on one reader's attention. The checks that will enforce those claims are its follow-ups.

### In the dissertation

- **The method:** how the artifact was verified, and why its claims are evidence rather than
  description.
- **Threats to validity:** the evaluation (#52–#54, #64, #152) relies on checks, not on review.

## F-003: Governance made computational still drifted from the governance it claimed, in both directions

- Status: established, 2026-12-12. Named by the maintainer from four instances that the cold-start
  test of the record found (#173). Refined on 2026-12-13 (maintainer): the lossy projection is
  presented as a structural limit, the stronger of the two shapes, and scoped to the loss that is
  structural. A fifth instance, in the process rather than the platform, was added on 2026-12-20
  (maintainer), and a sixth, in the evidence, the same day. The sixth shares one shape with two
  earlier cases, and that shape is a finding of its own, F-004 (maintainer, 2026-12-20). A seventh,
  the contract weaker than the enforcement again, was caught before it shipped, the same day.
- Research questions: RQ3 (GV). Divergence row: D-043.

### Claim

This platform was built to make governance computational:

- every write passes a closed model;
- the published JSON Schema is that model's export;
- every ADR names the check that fails when it is broken.

Yet four times the governance it claimed and the governance it enforced differed. They differed in
both directions:

- **The enforcement was weaker than the claim** (instances 1 to 3). A rule that the qualification,
  `SPEC.md` or an ADR stated did not run, or ran with no check that would notice it stop.
- **The published contract was weaker than the enforcement** (instance 4). The schema that a reader
  in another language validates against accepts documents the platform rejects.

None of the four failed a check, and review had read each claim. Each stayed hidden until a reading
went looking for it.

A fifth instance is in the process that builds the platform, not in the platform (instance 5). A
control that matched its claim when it was built stopped working, and nothing noticed: the first
direction again, arising in time rather than between two documents.

### Instances

#### 1. Product definitions, outside validation (D-039; open, #176)

- **The claim.** §4.4.4 rejects malformed metadata when a domain registers or updates a product,
  "a new Data Product rule" included. `SPEC.md` says every write is closed.
- **What ran.** `api/seed.py` writes each definition through a persistence class. No domain model
  validates it and no schema publishes it, although a definition is the metadata the control plane
  executes. No interface exists through which a domain registers a product at all.
- **How it was found.** The cold-start test (#173, G-01).
- **Open.** #176 gives definitions a model and a published schema, before #31.

#### 2. Compliance tags, required by nothing (D-040; fixed, #177)

- **The claim.** §4.4.4 rejects metadata with "missing compliance tags", and Listing 4.2 has
  `governance.compliance_tags`.
- **What ran.** An optional list of free strings, empty by default. Only the TXT connector sets one,
  so most Base Data versions are untagged and accepted. No row, ADR or document had mentioned the
  requirement: it was overlooked, not deferred.
- **How it was found.** The cold-start test (#173, G-02).
- **Decided** by the maintainer on 2026-12-12 (R9). The tags become terms of a published, versioned
  concept scheme, and an unknown term is rejected. The member becomes required, and one explicit
  term declares that no obligation applies, so "nobody considered it" and "none applies" no longer
  read the same. #177 implements it.
- **Fixed** in #199 (ADR 0010, D-045). The tag now declares which law applies, never that it is met,
  since an attestation the platform cannot verify would have been a new instance of this finding.
  The member is `applicable_laws`, required, and its rules hold in the model and in the published
  schema alike.

#### 3. A confirmation that named a test which did not exist (#187; fixed)

- **The claim.** ADR 0005's confirmation: the ingestion route's tests reject a payload with an
  unknown member. This is a claim of the record itself, the place where this project states how
  each decision is enforced.
- **What ran.** The models did reject unknown members, but the route's only such test rejected an
  unknown value. Had the models stopped rejecting them, nothing would have failed.
- **How it was found.** The cold-start test (#173, G-15).
- **Fixed.** #187 added the test, and an amendment to ADR 0005 discloses the gap.

#### 4. The published contract, weaker than the validator (D-041; open, #178)

- **The claim.** §4.4.4 makes JSON Schema "the formal validation mechanism", ISO timestamps
  included. #149's commit said that a reader in any language validates against exactly what the
  platform enforces.
- **What ran.**
  - The schema is not written by hand. It is generated from the validating model, and the `schemas`
    job fails if a published file differs from the model's export.
  - The export still drops what JSON Schema 2020-12 cannot express or does not assert: the
    period-alignment validator, and a timestamp's format, which is an annotation.
  - In the other direction, Pydantic's lax mode accepts values that the schema types strictly.
- **How it was found.** The cold-start test (#173, G-03 and G-11), confirmed by running a schema
  validator.
- **Open.** #178 decides what the schema promises against the validator.

#### 5. Mutation testing, stopped for nine days with nothing to notice (#223; fixed, mitigation open, #224)

- **The claim.** Threats I1 and I2 count mutation testing among what reduces them: it shows that the
  tests notice a change in the code, whoever wrote both. `docs/TESTING.md` describes a mutation score
  per module, and the `Mutation` workflow measures it on every push to `main` that touches the mutated
  code or its tests.
- **What ran.** Nothing, from 2026-12-10 to 2026-12-19: 25 consecutive runs failed before scoring a
  mutant.
  - #159 made a check of the record read `docs/vocab.ttl`, which mutmut's copy of the repository
    lacked, so mutmut's baseline run of the tests failed.
  - A second cause showed once the first was fixed: a test counted mutmut's trampolines as code.
  - The workflow is not one of the jobs `ok` requires, so no PR was blocked. No check of the record
    looks at a run after the merge.
- **How it was found.** By chance, on 2026-12-19. The maintainer asked the session-start check to
  look at scheduled workflows after an account switch, and the agent listed the latest runs on
  `main` by hand. No check reported it.
- **Fixed** in #223: mutmut's copy holds every tracked top-level path, and a test fails when a new one
  is not copied. **The mitigation is open:** #224 makes the session-start check report a workflow
  whose latest run on `main` failed. No mutation score was recorded during the outage: M2's were
  taken on 2026-12-07.

#### 6. A format checker that checked no format (#236; fixed)

- **The claim.** Every asset's contract is a valid ODCS v3.2.0 document, and every product's a valid
  ODPS v1.1.0 one (CL-032, CL-033). The tests validate each against the standard's pinned JSON Schema,
  with a format checker.
- **What ran.** The pinned schemas use the formats `uri` and `date-time`. `jsonschema` checks either
  only when an optional package is installed, and neither was, so any string passed. The ODCS tests had
  four negative controls, and none of them broke a format.
- **How it was found.** While #178 was scoped, on 2026-12-20: a spike showed that `jsonschema` asserts
  these formats only with the optional packages, and the repository's own environment lacked them.
- **Fixed** in #236. The packages are installed. A test fails on any format a pinned schema uses that
  the checker cannot check, and a negative control fails an ODPS document whose URL is not a URI.
  In ODCS every `uri` is on a server definition, which no contract here has, so there it stays
  vacuous (threat C6).
- **What was weaker was the evidence, not the artifact.** Once checked, every document was valid.

#### 7. Bounds published under keywords no validator knows (#247; fixed before it shipped)

- **The claim.** The published schema is the validating model's export, so it states what the model
  enforces; #237 existed to remove instance 4's contingent losses (ADR 0013).
- **What ran.** The quality score's bounds, 0 to 100, were written after a pydantic before-validator.
  Pydantic applies `Annotated` metadata in order, so the bounds could not reach the number inside the
  validator, and the export carried them as `ge` and `le`, which are not JSON Schema keywords. A
  validator treats a keyword it does not know as an annotation, so the contract would have accepted 150,
  which the model rejects. The `schemas` job would have passed it: it checks that a file is the export,
  not that the export is JSON Schema.
- **How it was found.** By reading the export's diff before the schema files were written, on
  2026-12-20. No check found it.
- **Fixed** in #247, before any version carried it. The bounds come first; a test fails on any exported
  keyword outside JSON Schema 2020-12, and the agreement test fails on 150 (F-004, instance 4).

### Mechanism

The drift took two shapes:

- **Authored apart** (instances 1 to 3). The claim was written in one place: the qualification,
  `SPEC.md`, an ADR. The enforcement was written in another: a persistence class, a default, the
  test suite. Nothing compared the two. This is F-002's mechanism, acting on the governance
  surface itself.
- **Projected with losses** (instance 4). Here there is one source, and the drift came anyway.
  Generating the contract from the validator removed hand-written divergence. The projection still
  dropped what its target language cannot say, and the published schema did not state what it had
  dropped.

The two shapes differ in kind, and the second is the stronger result:

- **Authored apart is a lapse of discipline.** Two documents written by different hands drift, and
  more discipline, or a check between them, fixes it.
- **Projected with losses is a limit of the target language.** It survives the textbook fix,
  generating the contract from the validator, because a projection loses whatever its target
  cannot say, however carefully it is generated.

Instance 4 lost three things, and only one of them is structural:

- **Structural: period alignment.** The rule relates two values of one document: every lineage
  entry's period equals the product's. JSON Schema 2020-12 has no keyword that refers to another
  value of the instance, since `const` and `enum` take literals.
  - The months form a finite set, so the rule could be enumerated as one `if`/`then` per month,
    about 120,000 of them. That is a schema no reader would audit, not an expression of the rule.
  - So the loss belongs to the pair of rule and target language, not to this generator. Any
    platform that enforces in code a relation between two values, over a domain too large or too
    open to enumerate, and publishes JSON Schema as its contract, publishes a contract weaker than
    its enforcement. Avro and Protocol Buffers, which constrain types only, lose more.
  - The domain's size is part of the claim. ADR 0011's rule also relates two values, the laws a
    product's inputs carry and the laws it declares. It can be published whole, one clause per law,
    because the set of laws is small and closed (#200).
- **Contingent: the timestamp's format.** It is an annotation by default in 2020-12. A generated
  `pattern`, or the format-assertion vocabulary, would assert it, so the language can say it and
  the generator did not.
- **Contingent: lax coercion.** The source accepts more than its own declared types, so the contract
  is stricter than the enforcement. Strict mode removes it at the source.

Issue #178 removes the two contingent losses. The structural one can only be stated: named in the
published contract, by generation from the same source. Removing them produced a third contingent loss
(instance 7): a rule of the source library's own, the order of a field's metadata, decided whether a
bound reached the contract. Generation from one source moves the drift into the generator, where a
check of the export against the target language catches it.

**In the process too** (instance 5). The first direction also arose in time, from a single source.
The control matched its claim when it was built. It stopped when the repository changed under it, and
nothing compared the claim with the control's continued operation. Authored apart is drift between two
documents; this is drift between a control and its own past. A check written once cannot catch it,
because the check is what stopped. Only something that watches the control's runs can (#224, and
threat I5 for the controls nothing watches).

So computation made governance checkable, not checked. Converging claim and enforcement takes one
source for both. Where the projection from that source loses something, it also takes a statement
of the loss, generated from the source, or a check of the projection against the source. Generation
alone cannot make a published contract complete. A contract in a standard language is complete only
for the rules that language can express, and whether a platform's rules all fall inside it is a
question to answer rule by rule.

### What fails if it recurs

| Instance | Check |
|---|---|
| 1 | nothing yet: #176 |
| 2 | `tests/unit/test_metadata.py` and `tests/unit/test_json_schema.py`: the model and the published schema reject the same undeclared laws; `tests/unit/test_vocabulary.py`: the scheme is the model's set |
| 3 | `tests/unit/test_ingestion_route.py`, for this claim only. No check ties an ADR's confirmation to the tests it names: #189 |
| 4 | the `schemas` job checks that each file is the model's export. Nothing checks what the export drops: #178 |
| 5 | #224, open: the session-start check reports a workflow whose latest run on `main` failed. Nothing reports a control that stops running instead of failing (threat I5, #241) |
| 6 | `tests/unit/test_contracts.py`: a format a pinned schema uses that the checker cannot check fails the test; `tests/unit/test_products_odps.py`: a URL that is not a URI fails validation |
| 7 | `tests/unit/test_schema_agreement.py`: a keyword outside JSON Schema 2020-12 in a published schema fails the test, except the project's one keyword at the root (#238), and so does a value the model rejects and the schema accepts |
| The general question | #189: every governance claim that is written apart from its enforcement is converged with it, or checked against it |

### Limits

- **One reading found all four.** Unlike F-001's instances, they share one way of being found and
  one reader (#173).
- **The evidence overlaps F-002.** Instances 1, 3 and 4 are also F-002's instance 5. F-002 is a
  claim about the method: an unchecked claim was found false. F-003 is a claim about the thesis:
  governance made computational still drifted from the governance it claimed. The same evidence
  supports both, so it does not count twice as independent support.
- **The structural shape rests on one rule and an argument.** Only instance 4 shows the contract
  weaker than the enforcement, and only its alignment rule is structural.
  - That JSON Schema cannot relate two values is a property of the language, read from its
    specification, not something observed here. This platform supplies one rule that needs it.
  - The generalization is therefore an argument from the language, not a count of instances. It
    holds wherever a platform's rules include a relation the contract language cannot state.
  - **Checked against the open backlog** (2026-12-16). #178 removes the two contingent losses, which
    is why they are not part of the claim. #200 publishes a relation between two values, which
    refuted the first wording ("a relation between two values") and added the condition on the
    domain. No other open issue changes what the contract can state.
- **Not every loss in instance 4 is structural.** The format and the coercion are contingent (see
  the mechanism). Presenting them as limits of the language would be wrong, since #178 removes them.
- **Selection.** The reading looked for gaps in this surface, so it shows that drift happened, not
  how often.
- **Instance 5 is in the process, not in the platform.** It shows the mechanism acting on the
  project's own controls. It is not evidence that the platform's governance drifted, and it does not
  count toward that claim. It was found differently from the other four: by an unrelated look at the
  runs on `main`, not by #173's reading.
- **Instance 6 is in the evidence.** The documents were valid. What the tests claimed to check, they
  did not, so it bears on how far a conformance claim's evidence reaches, not on the platform's
  governance.
- **Instance 7 never shipped.** It shows how the second direction arises in a generator, not that a
  published contract carried it. It is contingent, like instance 4's format and coercion, and does not
  bear on the structural shape.

### In the dissertation

- **§4.4.4 (validation):** which governance claims are enforced, and where. It names the model and
  its published contract separately, with what each covers.
- **§2.6 (federated governance):** the condition, either one source for claim and enforcement or a
  check between them.
- **The results and discussion:** a contribution, beside F-001. Its lossy-projection shape is a
  limit of publishing machine-readable contracts in a standard language, not a defect this
  platform happened to have, so the discussion presents it as reaching past the platform. The
  condition it sets is a published statement of each rule the contract cannot express, generated
  from the validator.
- **The evaluation:** the architectural review (#152) reports GV against the four instances.

## F-004: Checks passed while verifying nothing; a control counts only when it can fail, its failures are seen, and its stopping is noticed

- Status: established, 2026-12-20. Named by the maintainer as one shape of F-003's first direction.
  Restructured the same day (maintainer): its structure is the three properties a control needs; the
  first mutation baseline leads; #247's unpublished bounds are its fourth instance (F-003's seventh).
- Research questions: RQ3 (GV), and all four through the evaluation's validity. Divergence row: none.
  It changes no claim of the qualification. It bears on what a passing check is evidence of.

### Claim

A control counts only with three properties, and each can be missing while the control reports nothing
wrong:

1. **It can fail.** Something has shown that it fails when what it checks is broken. A check that
   cannot fail passes, and its pass looks like every other.
2. **Its failures are seen.** A red result that nobody reads is no control.
3. **Its stopping is noticed.** A check that no longer runs reports nothing, which looks like nothing
   to report.

The four instances below lack the first property, the one a pass hides. The clearest is the first. On
2026-12-07, at commit f00e12c, `main` was green, including a coverage gate that held the standards
projections at 92% of their lines and branches under unit tests (#120). The same unit tests detected
208 of the 1,355 mutants that type-check, a score of 15.4%: **84.6% of them went undetected** (#121).
Of those 1,147, 959 survived tests that ran their code, and no test reached 188.

The four had one observable, a pass, and one remedy: a negative control, a minimal change that the
check must reject and does. The rule they support:

**No verification counts as a control until something proves it can fail**, and a negative control
proves only the one check it breaks. So the rule's unit is the assertion, not the check (instance 3).

The other two properties have instances of their own, which a pass does not hide:

- **Failures not seen:** the `Mutation` workflow failed 25 times in nine days, and nobody saw it (F-003,
  instance 5). #224 reports such a run. The capture's alert (#242) is in the same position until the
  maintainer confirms that GitHub's notice of a failed run reaches them (R15 in `PLAN.md`): an alert
  that reaches nobody reads as coverage while providing none.
- **Stopping not noticed:** no instance yet. The mechanism is known: GitHub disables a public
  repository's scheduled workflows after 60 days without activity, so the capture would stop with
  nothing to report it (#241, deferred until merges stop for more than a few weeks). Threat I5 lists
  the controls that nothing watches.

### Instances

#### 1. The unit suite, against its first mutants (#121, 2026-12-07)

- **What passed.** The unit suite, and the per-layer coverage gate merged the same day (#120), which
  held `adapters/standards` at its measured 92.22%.
- **What it verified.** Of 1,934 mutants, 579 were stillborn: `mypy --strict` rejects them, so no such
  change can merge. Of the other 1,355, the tests detected 208; 959 survived and 188 were reached by no
  unit test. Nearly all were in the standards projections, whose code the tests executed and whose
  claims they never asserted: vocabulary terms, OpenLineage fields, access rights (`TESTING.md`).
- **The control.** Each mutant is one: a minimal change the tests must reject. #125 added the tests
  that the survivors asked for (15.4% to 48.8%), #131 and #132 those of the two kinds it left, and
  mutation testing became a permanent measure.

#### 2. The RDF Data Cube's nineteen constraints (#193, 2026-12-12)

- **What passed.** The Recommendation's nineteen integrity constraints, run as ASK queries over a
  revised product's cube. All nineteen held, and fourteen had nothing to show that they could fail.
- **What it verified.** Twelve could not have failed on that cube. Each asks about a feature it does
  not have: slices, a measure dimension, a code list, components marked required or optional. A query
  that matches nothing passes.
- **The control.** #209 gives each of the other seven a negative control, nine in all. It reports the
  twelve as vacuous and never adds them to the seven (`TESTING.md`, maintainer, 2026-12-15).

#### 3. A format checker that checked no format (#230 and #231, 2026-12-19)

- **What passed.** Every asset's ODCS contract and every product's ODPS document, validated against the
  standard's pinned schema with a format checker.
- **What it verified.** No format. The schemas use `uri` and `date-time`, which `jsonschema` checks only
  with optional packages that were not installed (F-003, instance 6).
- **The control.** The tests had negative controls, written to the rule of instance 2, and none of them
  broke a format. #236 adds a test that fails on any format of a pinned schema that the checker cannot
  check, and a control that fails a URL that is not a URI.

#### 4. Bounds published under keywords no validator knows (#247, 2026-12-20; never shipped)

- **What passed.** The `schemas` job, which fails when a published file differs from the model's export,
  would have accepted the new product schema.
- **What it verified.** That the file is the export, not that the export is JSON Schema. A bound written
  after a pydantic before-validator is exported as `ge` and `le`, which no JSON Schema keyword is, and a
  validator treats a keyword it does not know as an annotation. So a reader validating against the
  contract would have accepted a quality score of 150, which the model rejects (F-003, instance 7).
- **How it was found.** By reading the export's diff before the schema files were written. No check
  found it, and nothing required that reading.
- **The control.** #247 puts the bounds first and adds a test that fails on any exported keyword outside
  JSON Schema 2020-12, with no example document at all; its agreement test also rejects 150 on both
  sides. With the bounds after the validator again, both keyword tests and both record agreement tests
  fail.

### Mechanism

**Four mechanisms, one observable.**

- A test runs code that it does not assert on.
- A query asks about what is not there.
- A validator skips what it has no code for.
- A generator writes what no reader of its output enforces.

Each reports a pass. A pass that could not have been a failure looks exactly like one that could, and
nothing in the result tells them apart. Only a change that must make the check fail, and does,
separates them.

**Carried, not rediscovered.** The method came once and was applied again:

- `TESTING.md` calls the cube's controls "the mutation check above, applied to a query language";
- the Bitol tests were written with controls because of it.

That makes instances 3 and 4 the sharper results. In instance 3 the rule was known and applied, and the
check still verified nothing where it mattered: the controls were made per validator, and none broke a
format. Instance 4 came after the rule had been written down and on the day the shape was named, in a PR
whose purpose was to make the contract match the model, and on a surface no control covered. So every
assertion that a check claims needs either a control that breaks it or a statement that it is vacuous.

**Does the shape find new surfaces faster than controls close them?** Not on this evidence. What it
supports:

- each instance was on a surface that no earlier control covered: a test's assertions, a query's
  subject, a validator's formats, a generator's keywords;
- each control closed its own surface and said nothing about the next;
- naming the shape and stating the rule did not prevent the next instance, the same day.

What it does not support is a rate. Each instance was closed within days of being found, so the
controls kept pace with what was found. What is unknown is how many surfaces are unfound: the four were
found while doing other work, and no audit looked for vacuous passes across every check (see the
limits). The claim the evidence carries is the weaker one: a control is local, and the shape is not.

### What fails if it recurs

| Instance | Check |
|---|---|
| 1 | the `Mutation` workflow, after each merge that touches the mutated code: a score that drops shows tests that no longer fail. Nothing gates on the score (#181), nothing yet reports a failed run (#224), and nothing reports the workflow stopping (#241) |
| 2 | `tests/unit/test_datacube.py`: every constraint is verified by a control or is vacuous, and a feature the cube gains fails the test until a control exists |
| 3 | `tests/unit/test_contracts.py`: a format the checker cannot check fails the test; `tests/unit/test_products_odps.py`: a URL that is not a URI fails validation |
| 4 | `tests/unit/test_schema_agreement.py`: a keyword outside JSON Schema 2020-12 in any published schema fails the test, except the project's one keyword at the root (#238), and a value the model rejects that the schema accepts fails it too |
| A link the check skips | `tests/unit/test_skipped_links.py`: an exclusion in `lychee.toml` that `TESTING.md` does not list, with why and how its links were checked instead, fails, and so does one that skips no link (#250) |
| A new check | nothing. A check added without a control passes like one that has. `TESTING.md` states the rule for standards conformance only |

### Limits

- **Not independent.** Instances 2 and 3 applied the method of instance 1 (see the mechanism), and
  instance 4 was found by the agent that wrote the rule down. They show that the shape recurs under
  different mechanisms, twice after the rule was written down. They are not four discoveries of the
  rule.
- **Not new.** Each property has established forms, and the dissertation reads them at their origin
  before citing them:
  - a check that can fail: mutation testing (DeMillo, Lipton and Sayward, 1978) and vacuity detection
    in model checking (Beer et al., 1997; Kupferman and Vardi, 1999);
  - failures seen and stopping noticed: alerting and liveness monitoring in operations practice (a
    heartbeat, or a "dead man's switch"), which still needs a source read at its origin.

  What this finding adds is an observation: the first property failed in a data platform's governance
  checks, under four mechanisms, twice after the rule was written down, and the other two are
  observed or exposed in its own process.
- **The three properties classify; they are not the finding's result.** The result is the four
  instances and what the controls showed. The classification places the mutation outage, which the
  maintainer first grouped with them, where it belongs: its 25 runs failed and were not seen, the
  second property, and its remedy is watching (#224), not a control.
- **Selection.** No audit looked for vacuous passes across every check. All four were found while
  doing other work, the fourth by an unrequired reading, so this shows that the shape occurs, not how
  often.

### In the dissertation

- **The method:** each check is reported with the control that shows it can fail, or as vacuous, and
  each control that runs after the merge with what notices it fail and stop (threat I5). Conformance
  is reported in two categories (CL-014).
- **§5.3, the evaluation:** a conformance or test result counts only with its controls, and its
  vacuous part is stated.
- **The results and discussion:** a contribution of method, beside F-002, and not a novelty. The
  mutation baseline is its plainest statement: a green build and a 92% coverage gate, over tests that
  detected 15.4% of the mutants.
