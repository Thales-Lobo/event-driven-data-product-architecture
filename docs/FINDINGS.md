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
What it does not show; threats to validity.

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

## F-002: A claim about the artifact held only once a check enforced it

- Status: established, 2026-12-11. The agent's proposal, from the record of M1 and M2; the
  maintainer may reject it.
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
