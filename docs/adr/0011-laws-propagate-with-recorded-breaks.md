# ADR 0011: A product inherits its inputs' laws, and dropping one carries its reason

- Date: 2026-12-16
- Status: accepted. Decision 1 is the maintainer's proposal of 2026-12-15, adopted here after
  weighing it against the alternatives. The other decisions are the agent's. Approved by the maintainer
  on 2026-12-16, deriving instead of rejecting included.
  [ADR 0012](0012-restrictions-are-inherited.md) states the same rule for every restriction.
- Supersedes decision 4 of [ADR 0010](0010-compliance-tags-declare-applicable-law.md), for products.
  Its rule for Base Data stands and is restated in decision 2. The rest of ADR 0010 stays in force.
- Implementation: #200.

## Context and problem statement

ADR 0010 made every version declare which laws apply to it. Its decision 4 let a product declare its
own, with no relation to its inputs'. GDP declares `not_applicable` while services revenue, one of
its two inputs, declares the LGPD. The definition says so, and nothing records why.

That leaves two different situations with the same record:

- a domain decided that aggregation takes the output out of the law's scope;
- a domain forgot, or never knew, that an input was under the law.

The second is the likely mistake, and the platform would publish it as a declaration. ADR 0010 listed
this among its bad consequences and rejected the remedy "for now".

**What ADR 0010 missed.** The qualification had already taken a position. Its answer to RQ3 (§3.5,
p. 16) is that federated governance is enforced by mechanisms that "automatically propagate global
rules, including sensitive data tagging", and §3.3.3 (p. 14) credits Wider et al. (2023) with tags
that propagate "through downstream products". Decision 4 departed from both without saying so.

The question is how a law that applies to an input composes into the products computed from it.

## Decision drivers

- **The safe case is the default.** Forgetting must not remove an obligation.
- **§2.7 must still work** (p. 10): the platform shares "consolidated indicators without exposing the
  sensitive raw data that fueled them".
- **Claim only what is enforced** (F-003). The rule has to be one that a check can reject.
- **Fit the control plane.** An event that always fails blocks its partition (#49), so a rule must
  not turn one domain's declaration into another domain's outage.
- **Records are immutable.** Whatever explains a version is in that version.

## Prior art

| Source | What it says | What it leaves open here |
|---|---|---|
| Denning (1976), and the information-flow work that followed | A value computed from several sources takes the join of their labels | When a label may be lowered |
| Myers and Liskov (1997), the decentralized label model | Labels may be lowered by explicit declassification. "When data is derived from several sources, all the sources must agree to release the data" | It controls programs, and records no reason |
| [Apache Atlas](https://atlas.apache.org/2.0.0/ClassificationPropagation.html), Classification Propagation | A classification follows lineage by default, and a lineage edge can block one. The documented example is a PII column masked in a view | The block is an editable setting on an edge. The documentation describes no reason for it, and it belongs to no version |
| [Wider et al. (2023)](https://arxiv.org/abs/2307.02357), p. 6 | "Data sensitivity tags have to be carried over transitively along higher-order data product composition". The composing team can override the result both ways, and overrides "need to be reviewed and approved by central governance" | What an override records, and how a reader of the product can check it |

So propagation by default, with a local override, is **not a contribution of this work**. It is
established, and in a paper the qualification cites. What this ADR adds is narrower:

- the override is part of the product's immutable version, with its reason;
- the version holds what its inputs carried, so the rule can be checked from that one document;
- the rule is in the published contract, so a reader in any language can check it too;
- propagation needs no separate mechanism. A change in an input's laws is a new input version, and the
  event it publishes already recomputes the product.

## Considered options

### How laws compose

1. **Propagate by default, with a recorded break per law** (chosen).
2. **Keep self-declaration** (ADR 0010, decision 4). Rejected. A forgotten law and a considered one
   read the same, and it departs from the qualification's own answer to RQ3.
3. **Pure union, with no break.** Rejected, as in ADR 0010: GDP would be under the LGPD for ever, and
   §2.7's scenario would be impossible. The law itself provides for the exit: anonymized data "não
   serão considerados dados pessoais para os fins desta Lei", unless the process can be reversed
   with reasonable efforts (LGPD, art. 12).
4. **The rule registry declares which rules anonymize.** Rejected. Whether an output is still
   personal data depends on the rule and on the inputs together: a weighted sum over one company is
   not an aggregate. The definition names both, and the registry knows only the formula.

### Where the rule acts

1. **The control plane derives the product's laws, and the model rejects a version that breaks the
   rule** (chosen).
2. **The control plane rejects a definition that declares too few.** Rejected as the only mechanism:
   - the inputs' laws belong to their versions, which change after the definition is registered, so
     registration cannot check them;
   - at recalculation, the rejection would block the partition. A producer that starts declaring the
     LGPD would stop every product that depends on it, until someone edited each definition.

   Deriving gives the same guarantee without the outage: the product inherits the law.

### What a break says about who and when

1. **The law and the reason. Who and when are already in the version** (chosen). The maintainer's rule
   of 2026-12-13 asks an attestation to carry who attested and when, and a break is close to one: a
   judgement that the platform cannot verify.
   - Who is the version's `owner_domain`, the domain answerable for the product.
   - When is the version's creation. The first version that carries the break dates it.
2. **Members of its own for both.** Rejected. The first would repeat `owner_domain`, or name a person
   in a record that can never be changed or erased. The second would need a date the definition does
   not have until definitions are versioned (#31; ADR 0007, decision 6).

### Who must approve a break

1. **The product's domain alone, on the record** (chosen, for now).
2. **The input's owner agrees**, as in Myers and Liskov. Rejected here: a break says something about
   the output, which the product's domain knows and the input's owner does not.
3. **Central governance approves**, as in Wider et al. Not rejected, but nothing can carry it out yet:
   approval needs identities (#47) and an interface through which a domain registers a product
   (#31, D-039). Until then a definition is code in this repository, and the pull request that changes
   it is the review. The record holds what an approver would need.

## Decision

1. **A product version carries every law that any of its input versions carries, unless it declares a
   break for that law.** Its definition can add laws, since combining harmless inputs can produce
   personal data. It cannot drop one by leaving it out.
2. **Base Data declares its own laws**, through its producer's connector, as ADR 0010 decided. It has
   no inputs on the platform.
3. **Each `composition_lineage` entry carries the `applicable_laws` of the input version it pins.** An
   input version never changes, so the copy cannot go stale.
4. **`laws_not_inherited` is a required member of `DataProductMetadata`**, and it may be empty. Each
   element has:
   - `law`, one code of the closed set, never `not_applicable`;
   - `reason`, text that is not blank.

   The name says what happened. "Exempt" would mean that the law applies and is waived, and
   "discharged" would mean that its duties were met. The platform asserts neither.
5. **One rule, checked by the model at every write and read: the laws that the inputs carry and the
   version does not are exactly the laws in `laws_not_inherited`, each once.** It rejects:
   - a law dropped with no reason;
   - a break for a law that no input carries;
   - a law that is both declared and broken.
6. **The published JSON Schema states the same rule**, as one `if`/`then`/`else` per law, generated
   from the closed set.
7. **The control plane derives both members** from the definition and the input versions it read. A
   definition holds the laws it adds and the breaks it declares. A version records only the breaks that
   took effect, so a break for a law that no input carries yet leaves no trace. A definition that both
   adds and breaks one law is refused when it is registered.
8. **A break is a claim about the output of one rule version over these inputs.** It covers that law
   from any of them, because it is the output that is out of scope, not one input's contribution.
9. **The catalog publishes a break with DPV's terms and no new one**: `dpv:hasApplicability`, whose
   object is a `dpv:NotApplicable` with the law as its `dct:subject` and a `dpv:hasJustification`
   holding the reason as `dct:description`.
10. **`DataProductMetadata` goes to 3.0.0**, since both members are required. As in ADR 0010,
    decision 6, no reader for the earlier major is kept, and development volumes are reset.

GDP declares a break on the LGPD. Its reason is that the output is one weighted figure per month for
the whole economy, from which no person can be identified (LGPD, art. 12).

## Consequences

- **Good.** Leaving an obligation is a recorded act, and forgetting one has no effect. An auditor reads
  which law was dropped, from which input, by which domain, and why, in one document.
- **Good.** Laws propagate through the mechanism the dissertation is about: an input's new version
  reaches its products through an event, and no catalog job rewrites tags.
- **Bad.** The platform checks that a reason is present, never that it is true. A domain that writes a
  false reason is believed, as with every declaration. The gain is that the claim is explicit and has
  an owner.
- **Bad.** An inherited law is a presumption, not a finding. A product stays under a law until its domain
  says otherwise, so some will carry more laws than they need.
- **Bad.** A break can cover an input that its author did not consider. If industrial production started
  declaring the LGPD, GDP's break would cover it. The lineage shows which inputs carried the law, so a
  reader can see it, but nothing asks the domain to confirm.
- **Bad.** Every lineage entry repeats a fact of the version it pins, and product records from before the
  change must be reset.
- **Neutral.** `sensitivity_level` has the same gap: GDP is `INTERNAL` over a `RESTRICTED` input, with no
  reason recorded. Levels are ordered, so their default is a maximum and not a union. #203 decides it.

### How far this generalizes

Each claim below was checked against the open backlog, for a planned change that would refute it.

- **Composition over several levels is argued, not shown.** Products here depend on Base Data only. A
  union is associative, so the rule should hold at any depth, with each level starting from its inputs'
  laws *after* their breaks. #38 composes products from products. It is where this is tested.
- **The rule is in the contract because the set of laws is closed.** It relates two values of one
  document, which F-003 says JSON Schema cannot do in general. A small closed set can be enumerated, one
  clause per law, and here there is one. If the platform accepted any LexML URN, the rule would be lost
  from the contract as period alignment is. No open issue plans that.

## Confirmation

- **The model** (`tests/unit/test_metadata.py`) rejects each document of decision 5, a break with a
  blank reason, and a break for `not_applicable`.
- **The published schema** rejects the same documents, through a JSON Schema validator
  (`tests/unit/test_json_schema.py`).
- **The derivation** (`tests/unit/test_law_propagation.py`): a law is inherited when the definition says
  nothing, a break drops only its own law, an added law stays, and an unneeded break leaves no trace.
- **The write path** (`tests/integration/test_write_path.py`): GDP records the break, its lineage
  carries the laws its inputs were stored with, and a product with no break inherits the LGPD.
- **The projection** (`tests/unit/test_projections.py`): the break is published with terms that DPV 2.3
  describes.

## Amendments

- 2026-12-16 (#PRNUM): **Disclosure: what a version says about where its laws came from.** The maintainer
  asked, on approving this ADR, whether a version tells the laws that were declared from those that were
  inherited.
  - **It tells where each law that applies came from.** A law in some lineage entry's `applicable_laws`
    was inherited, from that input. One that no entry carries was added by the product's definition. Each
    inherited law that stopped is in `laws_not_inherited`. The model checks all three together, so the
    effective set never differs from the inputs' without the version saying how.
  - **It does not hold everything the definition declared.** Two declarations leave no trace: adding a law
    that an input already carries, which reads as inherited, and a break for a law that no input carries.
    Neither changes which laws apply to that version. They matter when an input changes later: a law can
    then read as added where the definition never moved.
  - **The definition has both**, and it is inserted once and never updated
    (`tests/unit/test_definitions.py`), so today it is still the one each version was computed under. That
    ends when #31 makes definitions editable. ADR 0007, decision 6, already requires each version to name
    its definition's version before then, and this is a second reason for it.
- 2026-12-16 (#PRNUM): **Prior art missed.** "What this ADR adds is narrower" was written without two works
  on propagating policies along a data flow: Daga et al. (2015) and Zhao et al. (2021). Nor does it
  mention that Microsoft Purview keeps a justification for a lowered label. ADR 0012 cites them and
  restates what remains.
