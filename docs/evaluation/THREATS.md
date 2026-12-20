# Threats to validity

**Question:** what could make the evaluation's conclusions wrong, or narrower than they look?
**Reader:** the author writing the evaluation chapter, and the committee looking for what it does not
show.

## How to use

- **Add a threat when it is found**, in the PR that raises it, not when the chapter is written.
- **Never delete one.** When it is answered, its state changes and names what answered it. A threat that
  was met is part of the argument.
- A limit of one finding stays in [`FINDINGS.md`](../FINDINGS.md), under that finding. This page holds
  what threatens the evaluation as a whole. What would refute one claim is in its row of
  [`CLAIMS.md`](CLAIMS.md).
- **State:** *open* (nothing answers it yet), *reduced* (something limits it), or *accepted* (it stays,
  and the dissertation says so).

## Construct validity

Does each measure measure what its name says?

| ID | Threat | What it puts in doubt | What answers it | State |
|---|---|---|---|---|
| C1 | The author defined the measures, and the author's harness takes them | Every number | The definitions and raw results are published, and anyone can rerun them (#204). Where an outside authority defines the check, it is used instead: W3C's Data Cube constraints, the OpenLineage and CloudEvents schemas | reduced |
| C2 | The latency metric stops when recalculation *starts*, though its help text says "persisted" | The event-to-product latency, which it understates | #114 corrects the definition before #52 measures it | open |
| C3 | `data_quality_score` is a constant: 99.0 for Base Data, 98.5 for products (D-011) | Any claim about quality. Until it is measured, only the member's presence is shown | #35 | open |
| C4 | Completeness is 1 by construction, until a source delivers many rows (ADR 0007) | The completeness descriptor as a measure, though not as a published term | The M3 connectors | open |
| C5 | A declaration is checked for presence and form, never for truth: the laws that apply, the reason for dropping one, the update frequency | Governance (GV). The platform shows that a domain answered, not that it answered rightly | Each declaration names its owner. Approval is undecided (#47) | accepted |
| C6 | A conformance constraint about a feature the document lacks passes without checking anything, and so does a format the validator has no checker for | "19 of 19 constraints hold", and "valid against the pinned schema" | Constraints are reported in two categories: for the Data Cube, seven verified by a negative control and twelve vacuously satisfied ([`TESTING.md`](../TESTING.md#conformance-is-reported-in-two-categories), #194). The ODCS and ODPS tests asked for `uri` and `date-time` checks that `jsonschema` makes only with optional packages, and got neither until 2026-12-20. A test now fails on any format of a pinned schema that the checker does not know, and a negative control fails an ODPS document whose URL is not a URI. In ODCS every `uri` is on a server definition, which no contract here has, so there it stays vacuous | reduced |
| C7 | The mutation score covers the layers with no I/O, and mutates function bodies, not the models' declarations | The score as a measure of the whole test suite | Stated beside every score ([`TESTING.md`](../TESTING.md#mutation-score)). Each PR's own mutation checks cover the rest | accepted |
| C8 | Onboarding effort is counted by the person who designed the connector interface | Organizational scalability (OS) | Files and lines are reported as what they are. An independent developer would be better evidence | accepted |

## Internal validity

Is the observed effect caused by what the evaluation says causes it?

| ID | Threat | What it puts in doubt | What answers it | State |
|---|---|---|---|---|
| I1 | One person wrote the platform, its tests, the experiments and their interpretation | The independence of every confirmation | Checks written by outside authorities, negative controls, and mutation checks, which fail whoever wrote the code | reduced |
| I2 | The same AI agent wrote the implementation and the tests that check it. A misconception shared by both is invisible to the suite: the tests pass because they expect the same mistake | That passing tests confirm the requirement, and not only the agent's reading of it | Only in part; see [below](#i2-what-limits-it-and-how-far) | reduced |
| I3 | The planes, the broker, the database and the load generator share one host | Latency and throughput: they compete for the same CPU and disk, and no network separates them | The host and the load are reported with each figure. One clock times both ends, so there is no clock skew | accepted |
| I4 | The scenarios were chosen by someone who knew how the system behaves | That the system handles what it was not designed for | Faults injected while it works (#51), and the revisions that really happened in the case study's series (#226, #64) | open |
| I5 | A control can stop with nothing to notice. Mutation testing, which I1 and I2 count among what reduces them, failed on every run from 2026-12-10 to 2026-12-19, and no check reported it ([F-003](../FINDINGS.md), instance 5) | Every answer on this page that names a control running after the merge or on a schedule, for as long as nobody watches it, and any statement that such a control holds today | Only in part; see [below](#i5-which-controls-are-watched) | open |

### I2: what limits it, and how far

The maintainer directs and reviews the work. These limit the threat further, and each one is partial:

| What limits it | What it adds | What it leaves |
|---|---|---|
| Checks specified by others: the Data Cube integrity constraints, the OpenLineage and CloudEvents schemas, the published vocabularies | The expected answer does not come from the agent. This is the strongest of the four | The agent chose them, pinned them and wired them to the code. They cover conformance to standards, not the business behaviour |
| Negative controls | A constraint is shown to fail on a document that breaks it | The agent wrote the broken document too |
| Mutation testing | The tests notice when the code changes | Not that the code was right. A test that expects the wrong result also kills its mutants. And it stopped for nine days with nothing to notice (I5) |
| A cold reading of the record against the qualification (#173, and #216 at the end) | It found requirements that the tests and the review had both missed | The reader is the same kind of agent, and can share its blind spots |

None of them replaces a person who knows the domain, and no such person reviews this work (E9).

**Disclosure.** The qualification's statement on the use of AI (p. 35) covers translation and fluency in
the text. It does not cover code, tests or documentation, so the dissertation needs a wider one. No rule
of IME-USP on the subject was found (2026-12-16), and its wording waits for one (R12 in
[`PLAN.md`](../PLAN.md)). The nearest national rule is CNPq's integrity policy
([Portaria 2.664 of 2026-03-06](https://abmes.org.br/arquivos/legislacoes/Portaria-cnpq-2664-2026-03-06.pdf)).
In research that CNPq supports, the text names each generative AI tool used, in any phase, and its
purpose (Art. 9, I, c). The policy as a whole covers users of the Lattes platform (Art. 4, II). Whether it
binds this dissertation is part of the question.

### I5: which controls are watched

A control is watched when its failure reaches someone before anything relies on it. It is unwatched
while failing when it fails where nobody looks, and unwatched when stopped when nothing notices it no
longer runs at all. These are the second and third of the three properties a control needs (F-004). A
notice GitHub sends counts only once the maintainer has confirmed that it arrives (R15 in `PLAN.md`):
until then an alert reads as coverage while providing none.

| Control | How it runs | What notices a failure | What notices it stop |
|---|---|---|---|
| The jobs `ok` requires: hooks, lint and types, the tests and their coverage gate, e2e, docs and links, schemas, the record, the plan | every PR | the merge is blocked | the merge is blocked: `ok` fails without them |
| The plan's agreement with GitHub | the daily CI run (#67) | GitHub notifies the maintainer, if the account's notification settings send failed runs: unconfirmed (R15) | nothing |
| The mutation score, Pages (the `edp:` namespace and the published schemas, ADR 0006), Release, Scorecard, CodeQL | after the merge on `main`, or on a schedule, gating nothing | nothing yet: #224 reports one whose latest run on `main` failed | nothing |
| The capture (#225) | daily, on a schedule | its own run fails when no run of the last 7 days captured both tables, and GitHub notifies the maintainer, if the account's notification settings send failed runs: unconfirmed (R15); a refused day alone is expected | nothing: #241, deferred until merges stop for more than a few weeks |
| A schedule itself | GitHub disables a public repository's schedules after 60 days without activity, which it does not define | — | nothing: #241 |
| Dependabot's weekly updates | GitHub's service | — | nothing: no PR reads the same as nothing to update |
| The rulesets on `main` and `capture/ibge` | repository settings | — | nothing |

So what this page says a control answers holds while the control runs, and for most of them nothing
shows that it still does. #224 covers a run that fails. Nothing covers a control that stops yet: a disabled
schedule, an ended service, a removed ruleset (#241). A result that rests on one of them is stated with the
date of the control's last run that shows it held.

## External validity

Does it hold beyond this case?

| ID | Threat | What it puts in doubt | What answers it | State |
|---|---|---|---|---|
| E1 | One case study, with one indicator computed from two inputs | That the architecture fits other products | #38 composes products from products. The rest is argued | accepted |
| E2 | One institution, in one country | That another agency has the same requirements | They are taken from the literature (§2.7), not from the institution. What is specific to this one is listed, and kept out of the domain with two exceptions ([`ARCHITECTURE.md`](../ARCHITECTURE.md#scope-what-is-general-and-what-is-specific)). That the architecture is general stays argued: one deployment does not show it | accepted |
| E3 | The inputs are sample data, one value per period, not published series (D-006) | "Real data pipeline" (§5.3), and anything about volume or variety (DS) | #226, once the implementations are done and reviewed, through the M3 connectors. The series are public and identified, to be captured raw as they change (#225, enabled again on GitHub's runners on 2026-12-20 after one day's refusal: D-054, D-057), with revisions that really happened ([`README.md`](README.md#the-case-studys-real-data)) | open |
| E4 | No domain expert has reviewed the products | That the Base Data and product separation meets an institution's needs (§4.10.2) | Nothing will: the review is withdrawn (D-052). E9 states what it leaves unverified | accepted |
| E5 | One broker with replication factor 1, one orchestrator process, three partitions | Behaviour at scale and under failover | The topology is reported. No claim is made beyond it | accepted |
| E6 | One law in one jurisdiction: the LGPD | That the composition of laws (ADR 0011) holds for laws that differ in how an obligation ends | The set is closed and extensible. Only the LGPD is exercised | accepted |
| E7 | The public series of the case study are not restricted, so real data never exercises a sensitive input | That a public indicator can be computed from a restricted input (§4.4.3) outside a constructed example | The scenario runs on sample data that declares the restriction, and the dissertation says so | accepted |
| E8 | The indicator's formula is the qualification's example (Eq. 4.1), not the method of the agency that publishes the GDP | That the platform can hold an institution's real rule, which follows about 300 variables | The output is never called the GDP ([`README.md`](README.md#the-case-studys-real-data)). Nobody who computes the real rule says what it needs (E9) | accepted |
| E9 | No domain practitioner reviewed the design or its products, and none will in this dissertation: the expert validation of §4.10.2 and §5.3 is withdrawn (D-052) | What only someone who does the work can confirm: that an institution's rules fit a registry of versioned rules, one formula per version; that the Base Data and product separation matches how its staff work; that a reason recorded in a product's version is enough to publish an indicator computed from a restricted input; that the lineage answers what staff are asked when a number changes; and that the services volume index, not nominal revenue, is the right input | Nothing in this dissertation. Each of these is presented as an argument from the design, never as a fit that was checked, and the dissertation says that no practitioner reviewed it. Institutional contact runs through the advisor and the CCDEP project | accepted |
